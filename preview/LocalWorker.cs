using System;
using System.Collections.Generic;
using System.Diagnostics;
using System.IO;
using System.Web.Script.Serialization;

// One private, non-networked classifier process per tray app. On exit, pipe
// EOF releases the worker even when the tray process did not shut down cleanly.
partial class ChatRoute {
    static readonly object localLock = new object();
    static Process localWorker;
    static bool miniWorker;

    static void StopLocalWorker() {
        lock(localLock) {
            var p = localWorker;
            localWorker = null;
            if(p == null) return;
            try {
                p.StandardInput.Close();
                if(!p.WaitForExit(150)) p.Kill();
            } catch(InvalidOperationException) {
            } catch(IOException) {
            } finally { p.Dispose(); }
        }
    }

    static string LocalQuery(byte[] bytes, out string status, bool mini=false) {
        status = "worker_error";
        lock(localLock) {
            try {
                if(localWorker == null || localWorker.HasExited || mini!=miniWorker) {
                    StopLocalWorker();
                    var file=Path.Combine(Root,mini?"mini_worker.pyz":"bridge.py");
                    var psi = new ProcessStartInfo(Python, "-I -B -S -u \"" + file + "\" --local-worker");
                    psi.UseShellExecute = false;
                    psi.CreateNoWindow = true;
                    psi.RedirectStandardInput = true;
                    psi.RedirectStandardOutput = true;
                    psi.EnvironmentVariables.Remove("OPENAI_API_KEY");
                    localWorker = Process.Start(psi);
                    miniWorker = mini;
                }
                if(bytes.Length > 65535) return "";
                var pipe = localWorker.StandardInput.BaseStream;
                var input = new byte[bytes.Length + 1];
                Buffer.BlockCopy(bytes, 0, input, 0, bytes.Length);
                input[bytes.Length] = 10;
                var send = pipe.WriteAsync(input,0,input.Length);
                if(!send.Wait(1200)) { StopLocalWorker(); return ""; }
                pipe.Flush();
                var read = localWorker.StandardOutput.ReadLineAsync();
                if(!read.Wait(2500) || read.Result == null) {
                    StopLocalWorker(); return "";
                }
                var result = new JavaScriptSerializer().Deserialize<Dictionary<string,string>>(read.Result);
                status = result["status"];
                return result["text"];
            } catch(Exception) {
                StopLocalWorker();
                return "";
            }
        }
    }
}
