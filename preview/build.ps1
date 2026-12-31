$fx=Join-Path $env:WINDIR 'Microsoft.NET\Framework64\v4.0.30319'
& "$fx\csc.exe" /nologo /target:winexe /platform:x64 /optimize+ /codepage:65001 /out:preview\ChatRoute.next.exe /r:System.Web.Extensions.dll /r:System.Security.dll /r:System.Windows.Forms.dll /r:System.Drawing.dll "/r:$fx\WPF\UIAutomationClient.dll" "/r:$fx\WPF\UIAutomationTypes.dll" "/r:$fx\WPF\WindowsBase.dll" preview\ChatRoute.cs preview\Routing.cs preview\Accept.cs preview\LocalWorker.cs
if($LASTEXITCODE -ne 0){throw 'compile failed'}
