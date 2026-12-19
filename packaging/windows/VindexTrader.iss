; Vindex Trader Inno Setup scaffold (WIN-1A foundation)
; Requires Inno Setup 6.x. Build after PyInstaller dist exists.
#define AppName "Vindex_Trader_v1"
#define AppExeName "VINDEX-AI-TRADER.exe"
#define AppVersion "0.1.0"
#define AppPublisher "Vindex"
#define AppId "{{A7F7D8B1-3D2A-4A4D-9B6A-4F6D4D9B1001}"

[Setup]
AppId={#AppId}
AppName={#AppName}
AppVersion={#AppVersion}
AppPublisher={#AppPublisher}
DefaultDirName={autopf}\Vindex Trader
DefaultGroupName=Vindex Trader
DisableProgramGroupPage=yes
OutputDir=..\..\artifacts\windows_installer
OutputBaseFilename=VINDEX-AI-TRADER-Setup-x64
Compression=lzma2
SolidCompression=yes
ArchitecturesInstallIn64BitMode=x64compatible
PrivilegesRequired=lowest
WizardStyle=modern

[Languages]
Name: "english"; MessagesFile: "compiler:Default.isl"

[Tasks]
Name: "desktopicon"; Description: "Create a desktop icon"; GroupDescription: "Additional icons:"

[Files]
Source: "..\..\dist\VINDEX-AI-TRADER\*"; DestDir: "{app}"; Flags: ignoreversion recursesubdirs createallsubdirs

[Icons]
Name: "{autoprograms}\Vindex_Trader_v1"; Filename: "{app}\{#AppExeName}"
Name: "{autodesktop}\Vindex_Trader_v1"; Filename: "{app}\{#AppExeName}"; Tasks: desktopicon

[Run]
Filename: "{app}\{#AppExeName}"; Description: "Launch Vindex_Trader_v1"; Flags: nowait postinstall skipifsilent

[UninstallDelete]
; Do not delete user data in %LOCALAPPDATA%\VindexTrader.
Type: filesandordirs; Name: "{app}\*"
