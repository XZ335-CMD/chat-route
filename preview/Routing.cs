using System;
using System.Collections.Generic;
using System.Diagnostics;
using System.Drawing;
using System.IO;
using System.Security.Cryptography;
using System.Text;
using System.Threading;
using System.Web.Script.Serialization;
using System.Windows.Automation;
using System.Windows.Forms;

partial class ChatRoute {
    static readonly string DataDir=Path.Combine(Environment.GetFolderPath(Environment.SpecialFolder.LocalApplicationData),"ChatRoute");
    static readonly string KeyPath=Path.Combine(DataDir,"openai.dpapi");
    static string ApiKey(){
        try{
            if(File.Exists(KeyPath))
                return Encoding.UTF8.GetString(ProtectedData.Unprotect(File.ReadAllBytes(KeyPath),null,DataProtectionScope.CurrentUser));
            return (Environment.GetEnvironmentVariable("OPENAI_API_KEY",EnvironmentVariableTarget.User) ??
                Environment.GetEnvironmentVariable("OPENAI_API_KEY") ?? "").Trim();
        }catch{return "";}
    }
    static void SaveKey(string value){
        Directory.CreateDirectory(DataDir);
        var blob=ProtectedData.Protect(Encoding.UTF8.GetBytes(value),null,DataProtectionScope.CurrentUser);
        string tmp=KeyPath+"."+Guid.NewGuid().ToString("N");
        File.WriteAllBytes(tmp,blob);
        if(File.Exists(KeyPath))File.Replace(tmp,KeyPath,null);
        else File.Move(tmp,KeyPath);
    }
    // Chromium can expose the message wrapper only through the raw tree.
    // FindAll then reports zero descendants even when RawViewWalker sees them.
    static bool ReadBubble(AutomationElement node,TreeWalker tree,StringBuilder text,int depth,ref int budget){
        if(depth>18 || --budget<0)return false;
        if(node.Current.ControlType==ControlType.Text){
            text.Append(node.Current.Name);
            return text.Length<=8000;
        }
        for(var child=tree.GetFirstChild(node);child!=null;child=tree.GetNextSibling(child)){
            if(!ReadBubble(child,tree,text,depth+1,ref budget))return false;
        }
        return true;
    }
    static string[] Context(Pane pane,bool compact=false){
        var recent=new List<string>();
        if(pane.thread==null)return recent.ToArray();
        var tree=TreeWalker.RawViewWalker;
        var copies=pane.thread.FindAll(TreeScope.Descendants,new AndCondition(
            new PropertyCondition(AutomationElement.ControlTypeProperty,ControlType.Button),
            new OrCondition(new PropertyCondition(AutomationElement.NameProperty,"复制消息"),
                            new PropertyCondition(AutomationElement.NameProperty,"Copy message"))));
        for(int n=copies.Count-1;n>=0 && n>=copies.Count-5 && recent.Count<4;n--){
            AutomationElement bubble=copies[n];
            for(int j=0;j<6;j++){
                bubble=tree.GetPreviousSibling(bubble);
                if(bubble==null)break;
                if(!bubble.Current.ClassName.Contains("bg-user-message"))continue;
                var chunks=NamedDescendants(bubble,ControlType.Text);
                StringBuilder sb=new StringBuilder();
                foreach(AutomationElement el in chunks){
                    var value=el.Cached.Name;
                    if(!String.IsNullOrEmpty(value))sb.Append(value);
                    if(sb.Length>8000)break;
                }
                int budget=100;
                if(sb.Length==0 && !ReadBubble(bubble,tree,sb,0,ref budget))break;
                if(sb.Length>0 && sb.Length<=8000){
                    if(compact && sb.Length>500){
                        int head=320,tail=sb.Length-179;
                        if(Char.IsHighSurrogate(sb[head-1]))head--;
                        if(Char.IsLowSurrogate(sb[tail]))tail++;
                        recent.Add(sb.ToString(0,head)+"…"+sb.ToString(tail,sb.Length-tail));
                    }else recent.Add(sb.ToString());
                }
                break;
            }
        }
        recent.Reverse();return recent.ToArray();
    }
    static string ThreadTitle(Pane pane,IntPtr w){
        if(pane.thread==null || pane.side)return "";
        var bounds=pane.thread.Current.BoundingRectangle;
        var filter=new PropertyCondition(AutomationElement.ControlTypeProperty,ControlType.Button);
        string title="";
        foreach(AutomationElement b in AutomationElement.FromHandle(w).FindAll(TreeScope.Descendants,filter)){
            var c=b.Current;
            if(c.IsOffscreen || !c.ClassName.Contains("px-conversation-title-inline") ||
               !bounds.Contains(c.BoundingRectangle.Left+5,bounds.Top+2) ||
               c.BoundingRectangle.Bottom>bounds.Top+10)continue;
            if(title!="")return "";
            title=c.Name;
        }
        return title;
    }
    class Memo {
        public string fingerprint="",mainline="",label="";
    }
    // Each tray selection owns its own cancellation, cooldown and GPT summary.
    // A result from the previous selection must never replace the new status.
    sealed class RoutingSession {
        public readonly string Engine;
        public readonly Memo Cache=new Memo();
        public DateTime RetryAfter=DateTime.MinValue;
        readonly CancellationTokenSource pending=new CancellationTokenSource();
        public RoutingSession(string engine) { Engine=engine; }
        public bool IsLocalModel {get{return Engine=="ml" || Engine=="mini";}}
        public CancellationToken Token { get {return pending.Token;} }
        public void Cancel(){pending.Cancel();}
        public int DebounceMs(string draft){
            if(!IsLocalModel)return Engine=="gpt"?900:450;
            // A question or a complete sentence is usually ready sooner. Do not
            // accelerate a trailing comma, ellipsis, or unfinished decimal.
            int end=draft.Length-1;
            while(end>=0 && "”’」』）】)]\"'".IndexOf(draft[end])>=0)end--;
            if(end>=0 && "。！？!?".IndexOf(draft[end])>=0)return 250;
            if(end>0 && draft[end]=='.' && Char.IsLetter(draft[end-1]))return 250;
            return 350;
        }
        public int PollMs {get{return Engine=="gpt"?235:150;}}
        public int NextLocalPoll(int remainingMs){
            // Use one final check near the deadline instead of rounding it up
            // to a multiple of 150 ms. Avoid two UIA traversals only 50 ms apart.
            if(remainingMs>PollMs+60)return PollMs;
            return Math.Max(15,remainingMs);
        }
    }
    static bool HasFull {get{return File.Exists(Path.Combine(Root,"bridge.py"));}}
    static string DefaultEngine {get{return HasFull?"ml":"mini";}}
    volatile RoutingSession routing=new RoutingSession(DefaultEngine);
    static string Query(string key,string draft,string[] history,string mode,bool side,out string status,
                        string title="",Memo memo=null,string engine="gpt",CancellationToken cancel=default(CancellationToken)){
        status="error";
        cancel.ThrowIfCancellationRequested();
        if(engine!="gpt" && engine!="rules" && engine!="ml" && engine!="mini")throw new ArgumentException("Invalid engine");
        bool online=engine=="gpt";
        if(!online){if(engine!="mini" || side)title="";memo=null;}
        var js=new JavaScriptSerializer();
        var fingerprint=memo==null?"":memo.fingerprint;
        var mainline=memo==null?"":memo.mainline;
        byte[] bytes=Encoding.UTF8.GetBytes(js.Serialize(new {engine,draft,history,mode,side,title,fingerprint,mainline}));
        cancel.ThrowIfCancellationRequested();
        if(engine=="ml" || engine=="mini"){
            var hint=LocalQuery(bytes,out status,engine=="mini");
            if(status!="worker_error" && status!="mini_error")return hint;
            if(!HasFull){status="mini_error";return "";}
            // The resident worker could not respond. Stay offline on retry.
            hint=Query("",draft,history,mode,side,out status,"",null,"rules",cancel);
            if(status=="rules" || status=="no_key")status="ml_error";
            return hint;
        }
        var psi=new ProcessStartInfo(Python,"-I -B -S \""+Path.Combine(Root,"bridge.py")+"\"");
        psi.UseShellExecute=false;psi.CreateNoWindow=true;
        psi.RedirectStandardInput=true;psi.RedirectStandardOutput=true;psi.RedirectStandardError=true;
        if(online && !String.IsNullOrEmpty(key))psi.EnvironmentVariables["OPENAI_API_KEY"]=key;
        else psi.EnvironmentVariables.Remove("OPENAI_API_KEY");
        using(var child=Process.Start(psi))
        using(cancel.Register(delegate {try{if(!child.HasExited)child.Kill();}catch(InvalidOperationException){}catch(System.ComponentModel.Win32Exception){}})){
            cancel.ThrowIfCancellationRequested();
            child.StandardInput.BaseStream.Write(bytes,0,bytes.Length);
            child.StandardInput.Close();
            if(!child.WaitForExit(11000)){child.Kill();status="timeout";return "";}
            var reply=js.Deserialize<Dictionary<string,string>>(child.StandardOutput.ReadToEnd());
            if(reply==null)return "";
            status=reply["status"];
            if(memo!=null){
                string total,hash,brief,origin;
                memo.label=reply.TryGetValue("count",out total)?"历史 "+total+" 条":"面板 "+history.Length+" 条";
                if(reply.TryGetValue("fingerprint",out hash) && reply.TryGetValue("mainline",out brief)
                    && reply.TryGetValue("summarySource",out origin)){
                    memo.fingerprint=hash;memo.mainline=brief;
                    memo.label+=(origin=="cached"?" · 复用主线":" · 已提炼主线")+" + 最近 4 条";
                }else{memo.fingerprint="";memo.mainline="";}
            }
            return reply["text"];
        }
    }
    static string Describe(string status){
        switch(status){
            case "ml":return "本地机器学习";
            case "mini":return "轻量分类器（离线）";
            case "mini_error":return "轻量分类器不可用，请检查文件和 Python 3.11";
            case "ml_error":return "本地模型不可用，已回退到规则";
            case "rules":return "仅使用本地规则";
            case "ok":return "GPT 路由已连接";
            case "no_key":return "未设 API Key，使用本地规则";
            case "quota":return "限流或额度不足，使用本地规则";
            case "auth":return "密钥或权限无效，使用本地规则";
            case "timeout":return "请求超时，使用本地规则";
            case "sensitive":return "本次仅保留在本地";
            case "skip":return "本次跳过";
            case "ready":return "已配置，等待首次请求";
            default:return "API 不可用，使用本地规则";
        }
    }
    ToolStripItem info;
    ToolStripMenuItem machine,miniItem,online,rules;
    void SelectEngine(string engine){
        var previous=routing;
        routing=new RoutingSession(engine);
        previous.Cancel();
        if(previous.IsLocalModel && previous.Engine!=engine) StopLocalWorker();
        if(routing.IsLocalModel && !paused){
            var session=routing;
            ThreadPool.QueueUserWorkItem(delegate {
                // Load the classifier before the first real draft. No window
                // inspection and no user history or keys are needed to warm it.
                lock(localLock){
                    if(session.Token.IsCancellationRequested)return;
                    string status;
                    LocalQuery(Encoding.UTF8.GetBytes("{\"draft\":\"本地模型预热\",\"history\":[]}"),out status,engine=="mini");
                }
            });
        }
        timer.Interval=routing.PollMs;
        machine.Checked=engine=="ml";
        miniItem.Checked=engine=="mini";
        online.Checked=engine=="gpt";
        rules.Checked=engine=="rules";
        info.Text=paused?"提醒已暂停":engine=="gpt"?
            Describe(ApiKey().Length==0?"no_key":"ready"):Describe(engine);
        ResetHint();
    }
    void ApiMenu(ContextMenuStrip menu){
        info=menu.Items.Add("路由状态");info.Enabled=false;
        machine=new ToolStripMenuItem("本地机器学习（默认）");
        miniItem=new ToolStripMenuItem("轻量分类器（离线）");
        online=new ToolStripMenuItem("GPT 语义路由（联网计费）");
        rules=new ToolStripMenuItem("仅使用本地规则");
        if(HasFull)menu.Items.Add(machine);
        if(!HasFull || File.Exists(Path.Combine(Root,"mini_worker.pyz")))menu.Items.Add(miniItem);
        if(HasFull)menu.Items.AddRange(new ToolStripItem[]{online,rules});
        miniItem.Click+=(s,e)=>SelectEngine("mini");
        machine.Click+=(s,e)=>SelectEngine("ml");
        online.Click+=(s,e)=>SelectEngine("gpt");
        rules.Click+=(s,e)=>SelectEngine("rules");
        if(HasFull)menu.Items.Add("设置 OpenAI API Key…").Click+=(s,e)=>Settings();
        menu.Items.Add(new ToolStripSeparator());
        SelectEngine(DefaultEngine);
    }
    void Settings(){
        ResetHint();
        using(var dlg=new Form()){
            dlg.Text="Chat Route · GPT 路由设置";dlg.StartPosition=FormStartPosition.CenterScreen;
            dlg.FormBorderStyle=FormBorderStyle.FixedDialog;dlg.MaximizeBox=false;dlg.MinimizeBox=false;
            dlg.AutoScaleMode=AutoScaleMode.Dpi;dlg.ClientSize=new Size(510,237);
            dlg.Font=new Font("Microsoft YaHei UI",9.5f);
            var label=new Label{Left=18,Top=16,Width=475,Height=88,Text="测试会将内置示例发往 OpenAI API，保存不切换路由。选用 GPT 时，停笔后会发送草稿、最近 4 条用户消息摘录，另取最多 24 条旧消息摘录提炼主线。按量计费。【本地】开头可跳过。"};
            var field=new TextBox{Left=18,Top=110,Width=474,UseSystemPasswordChar=true,MaxLength=512};
            var desc=new Label{Left=18,Top=146,Width=476,Height=28,Text=info.Text};
            var save=new Button{Left=332,Top=186,Width=160,Height=34,Text="测试并保存"};
            var remove=new Button{Left=18,Top=186,Width=125,Height=34,Text="清除本地密钥"};
            var cancel=new Button{Left=234,Top=186,Width=88,Height=34,Text="关闭",DialogResult=DialogResult.Cancel};
            remove.Click+=(s,e)=>{try{if(File.Exists(KeyPath))File.Delete(KeyPath);
                SelectEngine(routing.Engine=="gpt"?DefaultEngine:routing.Engine);
                field.Clear();desc.Text="已清除已保存密钥。"+info.Text;}catch{desc.Text="无法清除密钥";}};
            save.Click+=async (s,e)=>{
                var key=field.Text.Trim();
                if(key.Length==0)key=ApiKey();
                if(!key.StartsWith("sk-") || key.Length<20){desc.Text="请输入 OpenAI API Key";return;}
                save.Enabled=false;remove.Enabled=false;desc.Text="正在用内置示例验证…";
                try{
                    string state=await System.Threading.Tasks.Task.Run(delegate{
                        string t;Query(key,"我想开一个介绍哲学的公众号，如何起步？",new[]{"正在调试一个界面插件。"},null,false,out t);
                        return t;});
                    if(dlg.IsDisposed || !dlg.Visible)return;
                    if(state=="ok"){
                        SaveKey(key);field.Clear();
                        if(routing.Engine=="gpt")SelectEngine("gpt");
                        desc.Text=routing.Engine=="gpt"?"验证通过，密钥已保存。"+info.Text:
                            "密钥已保存。要使用 GPT，请在托盘菜单选择 GPT 语义路由。";
                    }else desc.Text="未保存，检查密钥、账户权限和网络 ("+state+")";
                }catch{if(!dlg.IsDisposed)desc.Text="测试或保存失败";}
                finally{if(!dlg.IsDisposed)save.Enabled=remove.Enabled=true;}
            };
            dlg.Controls.AddRange(new Control[]{label,field,desc,save,remove,cancel});
            dlg.CancelButton=cancel;dlg.AcceptButton=save;dlg.ShowDialog();
        }
    }
    string Analyze(Pane pane,string draft,IntPtr window,RoutingSession session){
        var cancel=session.Token;
        cancel.ThrowIfCancellationRequested();
        string status,mode=Mode(pane,draft);
        string[] context=Context(pane,session.IsLocalModel);
        cancel.ThrowIfCancellationRequested();
        bool cooldown=session.Engine=="gpt" && DateTime.UtcNow<session.RetryAfter;
        string engine=cooldown?"rules":session.Engine;
        var key=engine=="gpt"?ApiKey():"";
        string title="";
        if((key.Length>0 || engine=="mini") && context.Length>0 && !pane.side){
            try{title=ThreadTitle(pane,window);}catch(Exception){title="";}
        }
        if(GetForegroundWindow()!=window || Read(pane)!=draft || paused || cancel.IsCancellationRequested)return "";
        session.Cache.label="面板 "+context.Length+" 条";
        string answer=Query(key,draft,context,mode,pane.side,out status,title,session.Cache,engine,cancel);
        if(!cancel.IsCancellationRequested){
            if(engine=="gpt" && (status=="auth" || status=="quota" || status=="error" || status=="timeout"))
                session.RetryAfter=DateTime.UtcNow.AddSeconds(status=="timeout"?15:60);
            string label=cooldown?"GPT 暂缓，使用本地规则":
                engine=="rules" && status=="no_key"?Describe("rules"):Describe(status);
            BeginInvoke((Action)delegate{if(routing==session && !paused)info.Text=label+" · "+session.Cache.label;});
        }
        return answer;
    }
    static int TestLocalRouting(string engine){
        var session=new RoutingSession(engine);
        if(!session.IsLocalModel || session.PollMs!=150 ||
           session.DebounceMs("顺便问一下，什么意思？")!=250 ||
           session.DebounceMs("「解释一下这个概念。」")!=250 ||
           session.DebounceMs("继续优化这个版本")!=350 ||
           session.DebounceMs("带宽改为 1.")!=350 ||
           session.NextLocalPoll(250)!=150 || session.NextLocalPoll(100)!=100 ||
           session.NextLocalPoll(200)!=200 || session.NextLocalPoll(-5)!=15 ||
           new RoutingSession("rules").DebounceMs("问题？")!=450 ||
           new RoutingSession("gpt").DebounceMs("问题？")!=900)return 20;
        string status;
        try{
            var history=new[]{"正在对比两个方案的实验结果。"};
            var result=Query("","顺便问一下，置信区间是什么意思？",history,null,false,out status,
                  "ignored",new Memo(),session.Engine,session.Token);
            if(status!=engine || !result.StartsWith("侧边对话"))return 21;
            var pid=localWorker.Id;
            result=Query("","继续分析这次的实验结果",history,null,false,out status,"",null,engine,session.Token);
            if(status!=engine || result!="" || localWorker.Id!=pid)return 23;
            result=Query("","保留原思路，另试一种方法解释这组数据。",history,null,false,out status,"",null,engine,session.Token);
            if(status!=engine || !result.StartsWith("分支"))return 24;
            if(engine=="mini" && HasFull){
                foreach(var selected in new[]{"ml","mini"}){
                    Query("","继续分析这次的实验结果",history,null,false,out status,"",null,selected);
                    if(status!=selected || localWorker.Id==pid)return 25;
                    pid=localWorker.Id;
                }
            }
            session.Cancel();
            try{
                Query("","继续分析这次的实验结果",history,null,false,out status,"",null,engine,session.Token);
                return 22;
            }catch(OperationCanceledException){}
            return 0;
        }finally{StopLocalWorker();}
    }
}

