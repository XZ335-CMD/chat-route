[Setup]
AppId=XZ335-CMD.ChatRoute
AppName=Chat Route
AppVersion=3.2.0
VersionInfoVersion=3.2.0.0
AppPublisher=Chat Route
AppPublisherURL=https://github.com/XZ335-CMD/chat-route
DefaultDirName={localappdata}\Programs\Chat Route
PrivilegesRequired=lowest
ArchitecturesAllowed=x64compatible
ArchitecturesInstallIn64BitMode=x64compatible
MinVersion=10.0.17763
AppMutex=Local\ChatRoutePreview.2026.v2
DisableProgramGroupPage=yes
UninstallDisplayIcon={app}\preview\ChatRoute.exe
OutputDir=..\dist
OutputBaseFilename=ChatRoute-3.2.0-windows-x64-setup
Compression=lzma2
SolidCompression=yes
WizardStyle=modern
InfoBeforeFile=notice.txt

[Files]
Source: "..\preview\ChatRoute.next.exe"; DestDir: "{app}\preview"; DestName: "ChatRoute.exe"; Flags: ignoreversion
Source: "..\preview\bridge.py"; DestDir: "{app}\preview"
Source: "..\preview\context_link.py"; DestDir: "{app}\preview"
Source: "..\preview\local_ml.py"; DestDir: "{app}\preview"
Source: "..\preview\router_weights.py"; DestDir: "{app}\preview"
Source: "..\preview\mini_worker.pyz"; DestDir: "{app}\preview"
Source: "..\preview\history_source.py"; DestDir: "{app}\preview"
Source: "..\preview\gpt_route.py"; DestDir: "{app}\preview"
Source: "..\preview\suggest.py"; DestDir: "{app}\preview"
Source: "..\plugins\chat-route\route.py"; DestDir: "{app}\plugins\chat-route"
Source: "..\dist\embedded\*"; DestDir: "{app}\preview\runtime"; Flags: ignoreversion
Source: "..\LICENSE"; DestDir: "{app}"
Source: "..\README.md"; DestDir: "{app}"

[Icons]
Name: "{autoprograms}\Chat Route"; Filename: "{app}\preview\ChatRoute.exe"; WorkingDir: "{app}\preview"

[Run]
Filename: "{app}\preview\ChatRoute.exe"; Description: "Launch Chat Route"; Flags: postinstall nowait skipifsilent
