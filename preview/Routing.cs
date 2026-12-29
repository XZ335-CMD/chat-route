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
    static string[] Context(Pane pane){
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
                var chunks=bubble.FindAll(TreeScope.Descendants,new PropertyCondition(AutomationElement.ControlTypeProperty,ControlType.Text));
                StringBuilder sb=new StringBuilder();
                foreach(AutomationElement el in chunks){
                    var value=el.Current.Name;
                    if(!String.IsNullOrEmpty(value))sb.Append(value);
                    if(sb.Length>8000)break;
                }
                int budget=100;
                if(sb.Length==0 && !ReadBubble(bubble,tree,sb,0,ref budget))break;
                if(sb.Length>0 && sb.Length<=8000)recent.Add(sb.ToString());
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
    readonly Memo recentMemo=new Memo();
    static string Query(string key,string draft,string[] history,string mode,bool side,out string status,string title="",Memo memo=null){
        status="error";
        var psi=new ProcessStartInfo(Python,"-I -B -S \""+Path.Combine(Root,"bridge.py")+"\"");
        psi.UseShellExecute=false;psi.CreateNoWindow=true;
        psi.RedirectStandardInput=true;psi.RedirectStandardOutput=true;psi.RedirectStandardError=true;
        psi.EnvironmentVariables["OPENAI_API_KEY"]=key;
        var js=new JavaScriptSerializer();
        using(var child=Process.Start(psi)){
            var fingerprint=memo==null?"":memo.fingerprint;
            var mainline=memo==null?"":memo.mainline;
            byte[] bytes=Encoding.UTF8.GetBytes(js.Serialize(new {draft,history,mode,side,title,fingerprint,mainline}));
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
    ToolStripItem info,offline;
    bool localOnly=false;
    DateTime retryAfter=DateTime.MinValue;
    void ApiMenu(ContextMenuStrip menu){
        info=menu.Items.Add(Describe(ApiKey().Length==0?"no_key":"ready"));info.Enabled=false;
        menu.Items.Add("设置 OpenAI API Key…").Click+=(s,e)=>Settings();
        offline=menu.Items.Add("仅使用本地规则");
        offline.Click+=(s,e)=>{
            localOnly=!localOnly;offline.Text=localOnly?"恢复 GPT 路由":"仅使用本地规则";
            info.Text=localOnly?"本次运行仅用本地规则":Describe(ApiKey().Length==0?"no_key":"ready");
            retryAfter=DateTime.MinValue;ResetHint();
        };
    }
    void Settings(){
        ResetHint();
        using(var dlg=new Form()){
            dlg.Text="Chat Route · GPT 路由设置";dlg.StartPosition=FormStartPosition.CenterScreen;
            dlg.FormBorderStyle=FormBorderStyle.FixedDialog;dlg.MaximizeBox=false;dlg.MinimizeBox=false;
            dlg.AutoScaleMode=AutoScaleMode.Dpi;dlg.ClientSize=new Size(510,237);
            dlg.Font=new Font("Microsoft YaHei UI",9.5f);
            var label=new Label{Left=18,Top=16,Width=475,Height=88,Text="停笔后向 OpenAI API 发送草稿及同一会话最近 4 条用户消息摘录，首次或历史更新时另取最多 24 条旧消息摘录提炼主线。按量计费。用【本地】开头可跳过。密钥由 Windows 加密保存。"};
            var field=new TextBox{Left=18,Top=110,Width=474,UseSystemPasswordChar=true,MaxLength=512};
            var desc=new Label{Left=18,Top=146,Width=476,Height=28,Text=info.Text};
            var save=new Button{Left=332,Top=186,Width=160,Height=34,Text="测试并保存"};
            var remove=new Button{Left=18,Top=186,Width=125,Height=34,Text="清除本地密钥"};
            var cancel=new Button{Left=234,Top=186,Width=88,Height=34,Text="关闭",DialogResult=DialogResult.Cancel};
            remove.Click+=(s,e)=>{try{if(File.Exists(KeyPath))File.Delete(KeyPath);localOnly=true;
                offline.Text="恢复 GPT 路由";field.Clear();desc.Text=info.Text="已清除，本次运行仅用本地规则";}catch{desc.Text="无法清除密钥";}};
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
                        SaveKey(key);localOnly=false;offline.Text="仅使用本地规则";retryAfter=DateTime.MinValue;field.Clear();
                        info.Text=desc.Text="GPT API 验证通过，已启用";
                    }else desc.Text="未保存，检查密钥、账户权限和网络 ("+state+")";
                }catch{if(!dlg.IsDisposed)desc.Text="测试或保存失败";}
                finally{if(!dlg.IsDisposed)save.Enabled=remove.Enabled=true;}
            };
            dlg.Controls.AddRange(new Control[]{label,field,desc,save,remove,cancel});
            dlg.CancelButton=cancel;dlg.AcceptButton=save;dlg.ShowDialog();
        }
    }
    string Analyze(Pane pane,string draft,IntPtr window){
        var key=localOnly?"":ApiKey();
        string status,mode=Mode(pane);
        string[] context=Context(pane);
        string title="";
        if(key.Length>0 && context.Length>0 && !pane.side){
            try{title=ThreadTitle(pane,window);}catch(ElementNotAvailableException){}
        }
        if( GetForegroundWindow()!=window || Read(pane)!=draft || paused)return "";
        bool cooldown=DateTime.UtcNow<retryAfter;
        recentMemo.label="面板 "+context.Length+" 条";
        string answer=Query(cooldown?"":key,draft,context,mode,pane.side,out status,title,recentMemo);
        if(!localOnly && !cooldown){
            if(status=="auth" || status=="quota" || status=="error" || status=="timeout")
                retryAfter=DateTime.UtcNow.AddSeconds(status=="timeout"?15:60);
            string label=recentMemo.label;
            BeginInvoke((Action)delegate{if(!localOnly)info.Text=Describe(status)+" · "+label;});
        }
        return answer;
    }
}

