using System;
using System.Diagnostics;
using System.Drawing;
using System.Runtime.InteropServices;
using System.Threading;
using System.Windows.Automation;
using System.Windows.Forms;
using System.Text.RegularExpressions;

partial class ChatRoute {
    [DllImport("user32.dll")] static extern bool RegisterHotKey(IntPtr h,int id,uint modifier,uint key);
    [DllImport("user32.dll")] static extern bool UnregisterHotKey(IntPtr h,int id);
    const int AcceptId=0x4352;
    bool armed,applying;
    string choice="";
    readonly System.Windows.Forms.Timer guard=new System.Windows.Forms.Timer();
    void InstallGuard(){
        guard.Interval=35;
        guard.Tick+=(s,e)=>{if(GetForegroundWindow()!=currentWindow || paused || !Visible)ResetHint();};
    }
    void Disarm(){
        guard.Stop();
        if(armed){UnregisterHotKey(Handle,AcceptId);armed=false;}
        choice="";
    }
    protected override void OnVisibleChanged(EventArgs e){
        base.OnVisibleChanged(e);
        if(!Visible)Disarm();
    }
    protected override void WndProc(ref Message msg){
        if(msg.Msg==0x0312 && msg.WParam.ToInt32()==AcceptId){
            if(Visible && armed && !paused && !applying && GetForegroundWindow()==currentWindow){
                var w=currentWindow;var signature=last;var from=lastPane;var action=choice;
                Hide();applying=true;
                ThreadPool.QueueUserWorkItem(delegate {
                    string report="",dest="",hash="";
                    try{report=Accept(w,from,signature,action,out dest,out hash);}
                    catch(Exception ex){Debug.WriteLine(ex.GetType().Name);report="切换未确认，请检查当前面板和草稿。";}
                    try{BeginInvoke((Action)delegate{
                        applying=false;
                        if(dest!=""){lastPane=dest;last=hash;done=true;}
                        if(report!="")icon.ShowBalloonTip(4000,"Chat Route",report,ToolTipIcon.Info);
                    });}catch(InvalidOperationException){}
                });
            }else ResetHint();
            return;
        }
        base.WndProc(ref msg);
    }
    static bool Active(IntPtr hwnd){return GetForegroundWindow()==hwnd && Owned(hwnd);}
    static AutomationElement FindAction(AutomationElement container,ControlType type,string pattern,int attempts){
        var filter=new PropertyCondition(AutomationElement.ControlTypeProperty,type);
        for(int i=0;i<attempts;i++){
            if(i>0)Thread.Sleep(120);
            foreach(AutomationElement el in container.FindAll(TreeScope.Descendants,filter)){
                if(el.Current.IsEnabled && Regex.IsMatch(el.Current.Name??"",pattern,RegexOptions.IgnoreCase))return el;
            }
        }
        return null;
    }
    static bool Invoke(IntPtr w,AutomationElement element){
        object pat;
        if(element==null || !Active(w) || !element.TryGetCurrentPattern(InvokePattern.Pattern,out pat))return false;
        ((InvokePattern)pat).Invoke();return true;
    }
    static bool PickMenu(IntPtr w,AutomationElement button,ControlType type,string pattern){
        if(button==null||!Active(w))return false;
        var menu=(ExpandCollapsePattern)button.GetCurrentPattern(ExpandCollapsePattern.Pattern);
        if(menu.Current.ExpandCollapseState==ExpandCollapseState.Collapsed)menu.Expand();
        Thread.Sleep(350);
        var item=FindAction(AutomationElement.FromHandle(w),type,pattern,5);
        if(Invoke(w,item))return true;
        if(Active(w)&&menu.Current.ExpandCollapseState==ExpandCollapseState.Expanded)menu.Collapse();
        return false;
    }
    static bool Fork(IntPtr w,Pane src){
        if(src.side || src.thread==null)return false;
        var filter=new PropertyCondition(AutomationElement.ControlTypeProperty,ControlType.Button);
        var bounds=src.thread.Current.BoundingRectangle;
        foreach(AutomationElement b in AutomationElement.FromHandle(w).FindAll(TreeScope.Descendants,filter)){
            var c=b.Current;
            if(!c.IsOffscreen && c.ClassName.Contains("px-conversation-title-inline")
                && bounds.Contains(c.BoundingRectangle.Left+5,bounds.Top+2)
                && c.BoundingRectangle.Bottom<=bounds.Top+10)
                return PickMenu(w,b,ControlType.MenuItem,"^(分叉|分支|Fork|Fork chat)$");
        }
        return false;
    }
    static string priorModel,priorPane;
    static string Scope(IntPtr w,Pane pane){
        // The client can remount the editor on a mode switch. Keep the thread boundary.
        if(pane.thread==null || pane.side)return pane.id;
        var bounds=pane.thread.Current.BoundingRectangle;
        var filter=new PropertyCondition(AutomationElement.ControlTypeProperty,ControlType.Button);
        foreach(AutomationElement b in AutomationElement.FromHandle(w).FindAll(TreeScope.Descendants,filter)){
            var c=b.Current;
            if(!c.IsOffscreen && c.ClassName.Contains("px-conversation-title-inline") &&
               bounds.Contains(c.BoundingRectangle.Left+5,bounds.Top+2))
                return w.ToString()+":header:"+c.Name.GetHashCode();
        }
        return pane.id;
    }
    static int Effort(string label){
        var m=Regex.Match(label.Trim(),@"(?:^|\s)(低|中|高|极高|Low|Medium|High|Extra high|Ultra)$",RegexOptions.IgnoreCase);
        switch(m.Groups[1].Value.ToLowerInvariant()){
            case "低":case "low":return 0;
            case "中":case "medium":return 1;
            case "高":case "high":return 2;
            case "极高":case "extra high":return 3;
            case "ultra":return 4;
        }
        return -1;
    }
    static bool RestoreEffort(IntPtr w,Pane pane,string original){
        int goal=Effort(original);
        if(goal<0)return false;
        for(int i=0;i<5 && Active(w);i++){
            var b=FindAction(pane.parent,ControlType.Button,@"^GPT-",2);
            if(b==null)return false;
            string label=b.Current.Name;
            if(label==original)return true;
            int pos=Effort(label);
            if(pos<0 || !label.StartsWith(original.Trim().Split(' ')[0]+" "))return false;
            if(pos==goal)return true;
            var dropdown=(ExpandCollapsePattern)b.GetCurrentPattern(ExpandCollapsePattern.Pattern);
            if(dropdown.Current.ExpandCollapseState==ExpandCollapseState.Collapsed){
                dropdown.Expand();Thread.Sleep(500);
            }
            var slider=FindAction(AutomationElement.FromHandle(w),ControlType.MenuItem,@"^(强度|Effort)$",4);
            if(slider==null)return false;
            slider.SetFocus();Thread.Sleep(200);
            if(!slider.Current.HasKeyboardFocus || !Active(w) || b.Current.Name!=label)return false;
            SendKeys.SendWait(pos>goal?"{LEFT}":"{RIGHT}");
            Thread.Sleep(420);
            if(b.Current.Name==label)return false;
        }
        return false;
    }
    static bool LeavePersistent(IntPtr w,Pane pane){
        var button=FindAction(pane.parent,ControlType.Button,@"^GPT.*(?:Persistent|持续模式|∞)$",1);
        if(button==null || !Active(w))return false;
        bool same=priorModel!=null && priorPane==Scope(w,pane);
        var menu=(ExpandCollapsePattern)button.GetCurrentPattern(ExpandCollapsePattern.Pattern);
        if(menu.Current.ExpandCollapseState==ExpandCollapseState.Collapsed)menu.Expand();
        Thread.Sleep(480);
        try{
            var root=AutomationElement.FromHandle(w);
            var check=FindAction(root,ControlType.CheckBox,@"^(Persistent|持续模式)$",3);
            if(check==null || !Active(w))return false;
            var toggle=(TogglePattern)check.GetCurrentPattern(TogglePattern.Pattern);
            if(toggle.Current.ToggleState!=ToggleState.On)return false;
            toggle.Toggle();
            Thread.Sleep(650);
            bool restored=!same || RestoreEffort(w,pane,priorModel);
            priorModel=priorPane=null;
            return restored && !Regex.IsMatch(button.Current.Name,@"(Persistent|持续模式|∞)$");
        }finally{
            if(Active(w)){
                if(menu.Current.ExpandCollapseState==ExpandCollapseState.Expanded)menu.Collapse();
                Thread.Sleep(140);pane.edit.SetFocus();
            }
        }
    }
    static bool SetMode(IntPtr w,Pane pane,string target){
        if(target==null || Mode(pane)==target)return true;
        if(!Active(w) || !pane.edit.Current.HasKeyboardFocus)return false;
        if(Mode(pane)=="persistent" && target!="persistent"){
            if(!LeavePersistent(w,pane))return false;
            if(target=="normal")return true;
        }
        if(target=="persistent"){
            var prior=FindAction(pane.parent,ControlType.Button,@"^GPT-",1);
            priorModel=prior==null?null:prior.Current.Name;priorPane=Scope(w,pane);
        }
        if(target=="normal"){
            var undo=FindAction(pane.parent,ControlType.Button,@"^(退出计划模式|关闭计划模式|移除计划|退出持续模式|关闭持续模式|Exit plan mode|Remove plan mode|Disable persistent mode)$",1);
            return Invoke(w,undo);
        }
        if(target=="plan"){
            var tp=(TextPattern)pane.edit.GetCurrentPattern(TextPattern.Pattern);
            var caret=tp.DocumentRange;
            caret.MoveEndpointByRange(System.Windows.Automation.Text.TextPatternRangeEndpoint.End,caret,System.Windows.Automation.Text.TextPatternRangeEndpoint.Start);
            caret.Select();
        }
        var add=FindAction(pane.parent,ControlType.Button,@"^(添加文件等内容|Add files and more|Add files and tools)$",1);
        var command=target=="plan"?@"^(计划\s*使用.*计划.*技能|Plan\s+Use.*plan.*skill|计划模式|Plan mode)$":@"^(目标\s*现在使用 Persistent.*|持续模式|Persistent mode|Goal\s+.*Persistent.*)$";
        if(!PickMenu(w,add,ControlType.Button,command))return false;
        Thread.Sleep(400);
        if(!Active(w))return false;
        pane.edit.SetFocus();
        return Mode(pane)==target || (target=="plan" && Regex.IsMatch(Read(pane),@"^(Plan|计划)(\s|$)",RegexOptions.IgnoreCase));
    }
    static string Signature(string draft){
        return String.Concat(draft.Length,":",draft.GetHashCode());
    }
    static string Accept(IntPtr w,string from,string signature,string action,out string dest,out string hash){
        dest="";hash="";
        var src=Match(AutomationElement.FocusedElement,w);
        if(src==null || src.id!=from || !Active(w))return "";
        var draft=Read(src);
        if(signature!=Signature(draft) || draft.Length==0 || !src.edit.Current.HasKeyboardFocus)return "";
        bool fork=action.Contains("分支"),side=action.Contains("侧边"),fresh=action.Contains("新对话");
        string target=action.Contains("计划")?"plan":action.Contains("持续")?"persistent":action.Contains("普通")?"normal":null;
        Pane to=src;
        if(fork||side||fresh){
            if(!Active(w) || Read(src)!=draft)return "";
            if(fork){
                if(!Fork(w,src))return "未找到当前对话的分叉入口，原草稿保留。";
            }else{
                // Never synthesize Enter. The two fixed accelerators only navigate.
                SendKeys.SendWait(side?"^%s":"^n");
            }
            to=null;
            for(int attempt=0;attempt<28;attempt++){
                Thread.Sleep(120);
                if(!Active(w))break;
                try{
                    var next=Match(AutomationElement.FocusedElement,w);
                    if(next==null || next.id==from || !next.edit.Current.HasKeyboardFocus)continue;
                    if(src.thread!=null && next.thread!=null && String.Join(".",src.thread.GetRuntimeId())==String.Join(".",next.thread.GetRuntimeId()))continue;
                    Thread.Sleep(180);
                    if(!Active(w) || !next.edit.Current.HasKeyboardFocus)continue;
                    to=next;break;
                }catch(ElementNotAvailableException){}
            }
            if(to==null)return "请确认目标面板或分叉位置。未覆盖任何草稿。";
            var val=(ValuePattern)to.edit.GetCurrentPattern(ValuePattern.Pattern);
            var original=Read(to);
            if(original!=draft){
                if(original.Length!=0 || val.Current.IsReadOnly || !Active(w) || !to.edit.Current.HasKeyboardFocus ||
                   !String.IsNullOrWhiteSpace(val.Current.Value) || Read(to)!="")return "目标已有内容，未覆盖。原草稿留在原对话。";
                val.SetValue(draft);
                Thread.Sleep(260);
                if(!Active(w) || Read(to)!=draft)return "已切换，请检查草稿，原文保留在原对话。";
            }
        }
        dest=to.id;hash=signature;
        bool ok=SetMode(w,to,target);
        if(Active(w) && to.edit.Current.HasKeyboardFocus)hash=Signature(Read(to));
        return ok?"":"模式切换未确认，请在输入框检查模式。没有自动发送。";
    }
}

