#define MyAppName "CPU Monitor Pro"
#define MyAppVersion "1.0.0"
#define MyAppPublisher "Soham"
#define MyAppExeName "CPU Monitor Pro.exe"

[Setup]
AppId={{A4B8C931-5B72-4C8E-A912-CA0000000001}
AppName={#MyAppName}
AppVersion={#MyAppVersion}
AppPublisher={#MyAppPublisher}
DefaultDirName={autopf}\CPU Monitor Pro
DefaultGroupName=CPU Monitor Pro
UninstallDisplayIcon={app}\{#MyAppExeName}
SetupIconFile=icon.ico
OutputDir=installer
OutputBaseFilename=CPU-Monitor-Pro-Setup
PrivilegesRequired=admin
ArchitecturesInstallIn64BitMode=x64
Compression=lzma
SolidCompression=yes
WizardStyle=modern

[Tasks]
Name: "desktopicon"; Description: "Create a desktop shortcut"; GroupDescription: "Additional shortcuts:"

[Files]
Source: "dist\CPU Monitor Pro\*"; DestDir: "{app}"; Flags: ignoreversion recursesubdirs createallsubdirs

[Icons]
Name: "{group}\CPU Monitor Pro"; Filename: "{app}\{#MyAppExeName}"
Name: "{autodesktop}\CPU Monitor Pro"; Filename: "{app}\{#MyAppExeName}"; Tasks: desktopicon

[Run]
Filename: "{app}\{#MyAppExeName}"; Description: "Launch CPU Monitor Pro"; Flags: postinstall nowait skipifsilent
