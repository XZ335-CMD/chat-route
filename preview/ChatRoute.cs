using System;
using System.Drawing.Drawing2D;
using System.Drawing.Imaging;
using System.IO;
using System.Drawing;
using System.Diagnostics;
using System.Windows.Forms;
using System.Windows.Automation;
using System.Text;
using System.Threading;
using System.Runtime.InteropServices;
using System.Web.Script.Serialization;
using System.Text.RegularExpressions;
using Timer = System.Windows.Forms.Timer;

partial class ChatRoute : Form {
    [DllImport("user32.dll")] static extern IntPtr GetForegroundWindow();
    [DllImport("user32.dll")] static extern uint GetWindowThreadProcessId(IntPtr w,out uint pid);
    [DllImport("user32.dll")] static extern bool SetProcessDpiAwarenessContext(IntPtr context);
    const string Single = @"Local\ChatRoutePreview.2026.v2";
    static readonly string Root = AppDomain.CurrentDomain.BaseDirectory;
    static string Interpreter(){
        string relative=@"Programs\Python\Python311\python.exe";
        string path=Path.Combine(Environment.GetFolderPath(Environment.SpecialFolder.LocalApplicationData),relative);
        if(File.Exists(path))return path;
        var home=Environment.GetFolderPath(Environment.SpecialFolder.UserProfile);
        return String.IsNullOrEmpty(home)?path:Path.Combine(home,@"AppData\Local",relative);
    }
    static readonly string Python = Interpreter();
    static readonly string Brand = Path.Combine(Environment.GetFolderPath(Environment.SpecialFolder.ProgramFiles),@"WindowsApps\OpenAI.Codex_");
    static bool Owned(IntPtr window) {
        if(window==IntPtr.Zero) return false;
        uint pid; GetWindowThreadProcessId(window,out pid);
        using(var process=Process.GetProcessById((int)pid)) {
            if(!process.ProcessName.Equals("ChatGPT",StringComparison.OrdinalIgnoreCase) && !process.ProcessName.Equals("Codex",StringComparison.OrdinalIgnoreCase)) return false;
            string exe=process.MainModule.FileName;
            return exe.StartsWith(Brand,StringComparison.OrdinalIgnoreCase) && Regex.IsMatch(exe,@"\\app\\(ChatGPT|Codex)\.exe$",RegexOptions.IgnoreCase);
        }
    }
    class Pane {
        public AutomationElement edit, parent, thread;
        public Rectangle box;
        public string id;
        public bool side;
    }
    static bool EditorClass(string value) {
        return Regex.IsMatch(value ?? "", @"(?:^|\s)ProseMirror(?:\s|$)");
    }
    static Pane Match(AutomationElement edit,IntPtr window) {
        if(edit==null) return null;
        var c=edit.Current;
        if(c.ControlType!=ControlType.Edit || !EditorClass(c.ClassName) || c.IsPassword || c.IsOffscreen || !c.IsEnabled) return null;
        uint owner; GetWindowThreadProcessId(window,out owner);
        if(c.ProcessId!=owner) return null;
        var walker=TreeWalker.RawViewWalker;
        var par=walker.GetParent(edit);
        if(par==null || !par.Current.ClassName.Contains("ComposerLayoutBody")) return null;
        var r=c.BoundingRectangle;
        if(r.Width<140 || r.Height<12) return null;
        Pane pane=new Pane();
        pane.box=new Rectangle((int)r.Left,(int)r.Top,(int)r.Width,(int)r.Height);
        pane.edit=edit; pane.parent=par; pane.id=window.ToString()+":"+String.Join(".",edit.GetRuntimeId());
        for(int i=0;i<11 && par!=null;i++){
            string cls=par.Current.ClassName;
            if(Regex.IsMatch(cls,"side[-_]?chat",RegexOptions.IgnoreCase)) pane.side=true;
            if(cls.Contains("thread-scroll-container")){pane.thread=par;break;}
            par=walker.GetParent(par);
        }
        return pane;
    }
    // Fetch names in one UIA request instead of crossing processes once per button/chunk.
    static AutomationElementCollection NamedDescendants(AutomationElement root,ControlType type){
        var cache=new CacheRequest();
        cache.TreeScope=TreeScope.Element;
        cache.Add(AutomationElement.NameProperty);
        using(cache.Activate())
            return root.FindAll(TreeScope.Descendants,new PropertyCondition(AutomationElement.ControlTypeProperty,type));
    }
    static string Mode(Pane pane,string draft=null) {
        if(Regex.IsMatch(draft??Read(pane),@"^Plan\s+"))return "plan";
        foreach(AutomationElement b in NamedDescendants(pane.parent,ControlType.Button)) {
            var label=(b.Cached.Name??"").Trim();
            if(Regex.IsMatch(label,@"^(?:GPT[-\w. ]+\s+)?(?:持续模式|持续|Persistent|∞)$",RegexOptions.IgnoreCase)) return "persistent";
            if(Regex.IsMatch(label,@"^(?:退出计划模式|关闭计划模式|Exit plan mode|Remove plan mode)$",RegexOptions.IgnoreCase)) return "plan";
        }
        return null;
    }
    static string Read(Pane pane) {
        object pattern;
        if(!pane.edit.Current.HasKeyboardFocus || pane.edit.Current.IsPassword) return "";
        if(pane.edit.TryGetCurrentPattern(ValuePattern.Pattern,out pattern)){
            var v=((ValuePattern)pattern).Current;
            if(v.IsReadOnly) return "";
            if(!String.IsNullOrWhiteSpace(v.Value)) return v.Value.Trim();
        }
        if(pane.edit.TryGetCurrentPattern(TextPattern.Pattern,out pattern))
            return ((TextPattern)pattern).DocumentRange.GetText(1201).Trim();
        return "";
    }
    static string Classify(string prompt,string mode,bool side) {
        var start=new ProcessStartInfo(Python,"-I -S -B \""+Path.Combine(Root,"suggest.py")+"\"");
        start.UseShellExecute=false; start.CreateNoWindow=true;
        start.EnvironmentVariables.Remove("OPENAI_API_KEY");
        start.RedirectStandardInput=true; start.RedirectStandardOutput=true; start.RedirectStandardError=true;
        start.StandardOutputEncoding=Encoding.UTF8;
        using(var child=Process.Start(start)){
            var data=Encoding.UTF8.GetBytes(new JavaScriptSerializer().Serialize(new {draft=prompt,mode=mode,side=side}));
            child.StandardInput.BaseStream.Write(data,0,data.Length);
            child.StandardInput.Close();
            if(!child.WaitForExit(2000)){child.Kill();return "";}
            return child.StandardOutput.ReadToEnd().Trim();
        }
    }

    protected override bool ShowWithoutActivation {get{return true;}}
    protected override CreateParams CreateParams {
        get { var p=base.CreateParams; p.ExStyle|=0x08000000|0x80|0x20|0x80000; return p; }
    }
    readonly NotifyIcon icon=new NotifyIcon();
    readonly Timer timer=new Timer();
    readonly EventWaitHandle stop;
    string last="",lastPane="";
    volatile bool paused;
    bool busy;
    DateTime shown;
    long stableSince;
    bool done, owned;
    IntPtr currentWindow;
    ChatRoute(EventWaitHandle closeSignal) {
        stop=closeSignal; FormBorderStyle=FormBorderStyle.None; ShowInTaskbar=false;
        StartPosition=FormStartPosition.Manual; TopMost=true;
        var menu=new ContextMenuStrip();
        menu.Items.Add("对话分流 · 发送前提示").Enabled=false;
        InstallGuard();ApiMenu(menu);var pause=menu.Items.Add("暂停提醒");
        pause.Click+=(s,e)=>{
            paused=!paused; pause.Text=paused?"恢复提醒":"暂停提醒";
            SelectEngine(routing.Engine);
        };
        menu.Items.Add("退出").Click+=(s,e)=>Application.ExitThread();
        icon.Icon=SystemIcons.Information; icon.Text="Chat Route · 发送前提示"; icon.ContextMenuStrip=menu; icon.Visible=true;
        timer.Tick+=Tick; timer.Start();
    }
    protected override void Dispose(bool disposing) {
        if(disposing){
            routing.Cancel();Disarm();guard.Dispose();timer.Stop();timer.Dispose();
            icon.Visible=false;icon.Dispose();StopLocalWorker();
        }
        base.Dispose(disposing);
    }
    [StructLayout(LayoutKind.Sequential,Pack=1)]
    struct Blend {public byte op, flags, alpha, format;}
    [DllImport("user32.dll")] static extern bool UpdateLayeredWindow(IntPtr w,IntPtr target,ref Point dest,ref Size size,IntPtr src,ref Point origin,uint key,ref Blend blend,int flags);
    [DllImport("user32.dll")] static extern uint GetDpiForWindow(IntPtr w);
    [DllImport("gdi32.dll")] static extern IntPtr CreateCompatibleDC(IntPtr dc);
    [DllImport("gdi32.dll")] static extern IntPtr SelectObject(IntPtr dc,IntPtr obj);
    [DllImport("gdi32.dll")] static extern bool DeleteObject(IntPtr obj);
    [DllImport("gdi32.dll")] static extern bool DeleteDC(IntPtr dc);
    static void Round(Graphics g,Color fill,float x,float y,float w,float h,float r){
        using(var path=new GraphicsPath())
        using(var brush=new SolidBrush(fill)){
            float d=2*r;
            path.AddArc(x,y,d,d,180,90);path.AddArc(x+w-d,y,d,d,270,90);
            path.AddArc(x+w-d,y+h-d,d,d,0,90);path.AddArc(x,y+h-d,d,d,90,90);
            path.CloseFigure();g.FillPath(brush,path);
        }
    }
    static void Symbol(Graphics g,string kind,float cy,Color ink){
        var state=g.Save();g.TranslateTransform(23,cy);
        using(var pen=new Pen(ink,1.65f)){
            pen.StartCap=pen.EndCap=LineCap.Round;pen.LineJoin=LineJoin.Round;
            if(kind=="fork"){
                g.DrawLine(pen,-4,-4,-4,4);g.DrawBezier(pen,-4,3,-4,-1,4,2,4,-4);
                g.DrawEllipse(pen,-6,-8,4,4);g.DrawEllipse(pen,2,-8,4,4);g.DrawEllipse(pen,-6,4,4,4);
            }else if(kind=="side"){
                g.DrawLines(pen,new Point[]{new Point(-7,-6),new Point(7,-6),new Point(7,4),new Point(-1,4),new Point(-5,8),new Point(-5,4),new Point(-7,4),new Point(-7,-6)});
                g.DrawLine(pen,-3,-2,3,-2);g.DrawLine(pen,-3,1,0,1);
            }else if(kind=="plan"){
                for(int j=-5;j<=5;j+=5){g.DrawLine(pen,-1,j,7,j);g.DrawLine(pen,-6,j,-5,j);}
            }else if(kind=="loop"){
                g.DrawBezier(pen,0,0,-12,-16,-12,16,0,0);g.DrawBezier(pen,0,0,12,-16,12,16,0,0);
            }else{
                g.DrawLine(pen,-6,0,6,0);g.DrawLine(pen,0,-6,0,6);
            }
        }
        g.Restore(state);
    }
    static Bitmap Card(string result,float scale,int maxWidth,bool accept=true){
        var lines=result.Split('\n');string source=lines[0], reason=lines[1];
        bool fork=source.Contains("分支"),side=source.Contains("侧边"),fresh=source.Contains("新对话");
        string kind=fork?"fork":side?"side":fresh?"new":source.Contains("计划")?"plan":source.Contains("持续")?"loop":"normal";
        string mode=source.Contains("计划")?"计划模式":source.Contains("持续")?"持续模式":source.Contains("普通")?"普通模式":"";
        string label=fork?"建议开分支":side?"建议用侧边对话":fresh?"建议开新对话":"建议用"+mode;
        if((fork||side||fresh)&&mode!="")label+=" · "+mode;
        string note=fork?"保留原方案，另试一版":side?"单独追问，不打断主线":reason.Contains("独立判断")?"避开已有结论的影响":"新话题可以单独聊";
        if(mode=="计划模式")note=reason.Contains("没有改善")?"先复核假设，再决定下一步":"先比较方案，再动手";
        if(mode=="持续模式")note="按目标持续迭代";
        if(mode=="普通模式")note="这一步可以直接完成";
        if(reason!="本地规则" && reason!="示例" && reason.Length>1 && reason.Length<=26)note=reason.TrimEnd('。');
        string shortcut=accept?" Tab ":"";
        Color accent=side?Color.FromArgb(37,106,173):kind=="loop"?Color.FromArgb(10,131,106):Color.FromArgb(106,77,201);
        using(var bold=new Font("Microsoft YaHei UI",14f,FontStyle.Bold,GraphicsUnit.Pixel))
        using(var normal=new Font("Microsoft YaHei UI",13f,FontStyle.Regular,GraphicsUnit.Pixel))
        using(var mono=new Font("Consolas",13f,FontStyle.Regular,GraphicsUnit.Pixel))
        using(var main=new SolidBrush(Color.FromArgb(34,35,41)))
        using(var sub=new SolidBrush(Color.FromArgb(96,99,111)))
        using(var fmt=new StringFormat(StringFormat.GenericTypographic)){
            int a,b;
            using(var temp=new Bitmap(1,1))
            using(var gg=Graphics.FromImage(temp)){
                a=(int)Math.Ceiling(gg.MeasureString(label,bold,999,fmt).Width);
                b=(int)Math.Ceiling(gg.MeasureString(note,normal,999,fmt).Width);
            }
            int cap=Math.Max(190,(int)(maxWidth/scale));
            int key=shortcut==""?0:62;
            bool stacked=44+a+23+b+key+16>cap;
            if(stacked && 44+a+key+16>cap)key=0;
            int w=stacked?Math.Max(44+a+key+16,44+b+16):44+a+23+b+key+16;
            int h=stacked?62:46;
            var image=new Bitmap((int)Math.Ceiling((w+28)*scale),(int)Math.Ceiling((h+28)*scale),PixelFormat.Format32bppPArgb);
            using(var g=Graphics.FromImage(image)){
                g.SmoothingMode=SmoothingMode.AntiAlias;
                g.TextRenderingHint=System.Drawing.Text.TextRenderingHint.AntiAliasGridFit;
                g.ScaleTransform(scale,scale);g.TranslateTransform(14,12);
                for(int i=10;i>0;i--)Round(g,Color.FromArgb((11-i)/4+1,20,20,40),-i,3-i,w+2*i,h+2*i,15+i);
                Round(g,Color.FromArgb(225,225,233),0,0,w,h,15);
                Round(g,Color.White,1,1,w-2,h-2,14);
                int mid=stacked?20:23;
                Round(g,Color.FromArgb(23,accent),9,h/2-14,28,28,14);
                Symbol(g,kind,h/2,accent);
                g.DrawString(label,bold,main,44,mid-10,fmt);
                if(!stacked)Round(g,Color.FromArgb(222,223,231),44+a+11,mid-7,1,14,.5f);
                g.DrawString(note,normal,sub,stacked?44:44+a+23,stacked?33:mid-9,fmt);
                if(key>0){
                    Round(g,Color.FromArgb(244,244,248),w-60,mid-11,48,22,6);
                    g.DrawString(shortcut,mono,sub,w-54,mid-7,fmt);
                }
            }
            return image;
        }
    }
    void ShowHint(string result,Rectangle box) {
        if(result.Split('\n').Length!=2)return;
        Text="建议 "+result.Split('\n')[0];
        var screen=Screen.FromRectangle(box).WorkingArea;
        float scale=Math.Max(1f,GetDpiForWindow(GetForegroundWindow())/96f);
        bool bind=timer.Enabled && currentWindow!=IntPtr.Zero && GetForegroundWindow()==currentWindow && !paused;
        using(var card=Card(result,scale,Math.Min(screen.Width-36,box.Width),bind || !timer.Enabled)){
            int x=Math.Max(screen.Left,Math.Min(box.Left-(int)(14*scale),screen.Right-card.Width));
            int y=box.Top-card.Height-(int)(7*scale);
            if(y<screen.Top)y=box.Bottom+(int)(40*scale);
            if(y+card.Height>screen.Bottom)return;
            Point dest=new Point(x,y), origin=Point.Empty;Size size=card.Size;
            Bounds=new Rectangle(dest,size);
            var dc=CreateCompatibleDC(IntPtr.Zero);
            var bmp=card.GetHbitmap(Color.FromArgb(0)); var old=SelectObject(dc,bmp);
            try{
                Blend blend=new Blend{alpha=255,format=1};
                if(!UpdateLayeredWindow(Handle,IntPtr.Zero,ref dest,ref size,dc,ref origin,0,ref blend,2))return;
                shown=DateTime.UtcNow; Show();
                if(bind && currentWindow==GetForegroundWindow()){armed=RegisterHotKey(Handle,AcceptId,0x4000,9);
                    if(armed){choice=result.Split('\n')[0];guard.Start();}else{info.Text="Tab 已被占用";Hide();}}
            }finally{SelectObject(dc,old);DeleteObject(bmp);DeleteDC(dc);}
        }
    }
    void ResetHint(){last="";lastPane="";done=false;if(Visible)Hide();else Disarm();}
    // Debounce the draft itself. Mouse activity does not invalidate the draft.
    void Tick(object sender,EventArgs e){
        if(stop.WaitOne(0)){Application.ExitThread();return;}
        var session=routing;
        bool local=session.IsLocalModel;
        // A custom interval is only for a pending ML draft, never idle polling.
        if(local && timer.Interval!=session.PollMs)timer.Interval=session.PollMs;
        var w=GetForegroundWindow();
        if(currentWindow!=w){
            ResetHint(); currentWindow=w; owned=false;
            try {owned=Owned(w);}catch{currentWindow=IntPtr.Zero;}
        }
        if(Visible && (DateTime.UtcNow-shown).TotalSeconds>7)Hide();
        if(!owned || paused || busy || applying)return;
        string prior=last, priorPane=lastPane;
        bool pending=!done && prior.Length>0;
        long since=stableSince;
        bool ready=pending && !local &&
            (Stopwatch.GetTimestamp()-since)*1000L/Stopwatch.Frequency>=session.DebounceMs("");
        busy=true;
        ThreadPool.QueueUserWorkItem(delegate {
            string text="",answer="",key="";Rectangle box=Rectangle.Empty;
            bool evaluated=false;
            long observed=0;
            int delay=0;
            try {
                if(GetForegroundWindow()==w){
                    var pane=Match(AutomationElement.FocusedElement,w);
                    if(pane!=null && GetForegroundWindow()==w){
                        string draft=Read(pane);
                        if(draft.Length>=4 && draft.Length<=1200){
                            box=pane.box;key=pane.id;
                            text=String.Concat(draft.Length,":",draft.GetHashCode());
                            if(local){
                                observed=Stopwatch.GetTimestamp();
                                delay=session.DebounceMs(draft);
                                ready=pending && (observed-since)*1000L/Stopwatch.Frequency>=delay;
                            }
                            if(ready && text==prior && key==priorPane){
                                answer=Analyze(pane,draft,w,session);
                                evaluated=true;
                                if(GetForegroundWindow()!=w || Read(pane)!=draft){
                                    answer="";text="";key="";evaluated=false;
                                }
                            }
                        }
                    }
                }
            }catch(Exception ex){Debug.WriteLine(ex.GetType().Name);}
            try { BeginInvoke((Action)delegate {
                busy=false;
                if(session!=routing || paused || applying || GetForegroundWindow()!=w || currentWindow!=w)return;
                if(text!=last || key!=lastPane){
                    ResetHint();last=text;lastPane=key;
                    stableSince=local?observed:Stopwatch.GetTimestamp();
                }else if(evaluated){
                    done=true;
                    if(answer.Length>0)ShowHint(answer,box);
                }
                // A failed UIA read during classification can leave a draft
                // pending. Retry that case at normal polling speed.
                if(local && !done && last.Length>0 && (!ready || text!=prior || key!=priorPane)){
                    long elapsed=(Stopwatch.GetTimestamp()-stableSince)*1000L/Stopwatch.Frequency;
                    timer.Interval=session.NextLocalPoll(delay-(int)Math.Min(elapsed,delay));
                }
            }); }catch(InvalidOperationException){}
        });
    }
    static int OverlayTest(){
        Application.EnableVisualStyles();
        using(var ev=new EventWaitHandle(false,EventResetMode.AutoReset))
        using(var form=new ChatRoute(ev)){
            form.timer.Stop();
            var screen=Screen.PrimaryScreen.WorkingArea;
            var box=new Rectangle(screen.Right-530,screen.Bottom-110,500,60);
            var original=GetForegroundWindow();
            form.ShowHint("分支（/fork）\n不会发送消息，此提示会自动消失。",box);
            Application.DoEvents();
            form.Refresh();
            bool ok=form.Visible && form.Bounds.Bottom<box.Top && form.Bounds.Left<=box.Left && box.Left-form.Bounds.Left<75 && GetForegroundWindow()==original;
            Thread.Sleep(450);
            form.Hide();
            return ok?0:7;
        }
    }
    static int Probe(){
        int matched=0;
        foreach(AutomationElement item in AutomationElement.RootElement.FindAll(TreeScope.Children,Condition.TrueCondition)){
            try{
                var handle=new IntPtr(item.Current.NativeWindowHandle);
                if(!Owned(handle))continue;
                var edits=item.FindAll(TreeScope.Descendants,new PropertyCondition(AutomationElement.ControlTypeProperty,ControlType.Edit));
                foreach(AutomationElement edit in edits)if(Match(edit,handle)!=null)matched++;
            }catch{}
        }
        return matched>0?0:5;
    }
    [STAThread] static int Main(string[] args){
        try {
            SetProcessDpiAwarenessContext(new IntPtr(-4));
            if(args.Length==1 && args[0]=="--context-check"){
                var win=GetForegroundWindow();
                if(!Owned(win))return 9;
                var input=Match(AutomationElement.FocusedElement,win);
                return input==null?8:10+Context(input).Length;
            }
            if(args.Length==1 && args[0]=="--render"){
                string[] samples={"分支（/fork）","侧边对话（/side）","分支（/fork） + 计划模式","当前对话 + 持续模式","新对话"};
                using(var sheet=new Bitmap(460,404))
                using(var canvas=Graphics.FromImage(sheet)){
                    canvas.Clear(Color.FromArgb(249,249,250));
                    int i=0,y=6;
                    foreach(var sample in samples){
                        using(var card=Card(sample+"\n示例",1,i==2?306:420)){
                            canvas.DrawImageUnscaled(card,8,y);y+=card.Height;i++;
                        }
                    }
                    sheet.Save(Path.Combine(Root,"ui-preview.png"),ImageFormat.Png);
                }
                return 0;
            }
            if(args.Length==1 && args[0]=="--overlay-test")return OverlayTest();
            if(args.Length==1 && args[0]=="--probe")return Probe();
            if(args.Length==1 && args[0]=="--test-mini")return TestLocalRouting("mini");
            if(args.Length==1 && args[0]=="--test-ml")return TestLocalRouting(DefaultEngine);
            if(args.Length==1 && args[0]=="--test"){
                if(!HasFull)return TestLocalRouting("mini");
                return EditorClass("ProseMirror") && EditorClass("ProseMirror ProseMirror-focused") &&
                       EditorClass("extra ProseMirror") && !EditorClass("ProseMirror-other") &&
                       Classify("顺便问一下，为什么寄生电容会影响放大器的增益？",null,false).Contains("侧边对话") &&
                       Classify("探索另一种接收机架构，目前方案尚未确定，先比较几种技术路线。",null,false).Contains("计划模式") &&
                       Classify("继续跑剩余 PVT 验证",null,false)=="" ? 0:6;
            }
            if(args.Length==1 && args[0]=="--stop"){
                using(var evt=EventWaitHandle.OpenExisting(Single+".stop"))evt.Set();return 0;
            }
            bool created;
            using(var mutex=new Mutex(true,Single,out created)){
                if(!created)return 0;
                using(var ev=new EventWaitHandle(false,EventResetMode.AutoReset,Single+".stop")){
                    Application.EnableVisualStyles();
                    using(var form=new ChatRoute(ev)){
                        var h=form.Handle;
                        if(HasFull && args.Length==1 && args[0]=="--settings")form.BeginInvoke((Action)form.Settings);
                        Application.Run();
                    }
                }
            }
            return 0;
        }catch{return 1;}
    }
}



