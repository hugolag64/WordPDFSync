#define MyAppName "WordPdfSync"
#define MyAppVersion "0.1.0"
#define MyAppPublisher "WordPdfSync"
#define MyAppExeName "WordPdfSync.exe"

[Setup]
AppId={{B8E3E64B-6F4B-4B61-8B9F-6F4AB7FD9D58}
AppName={#MyAppName}
AppVersion={#MyAppVersion}
AppPublisher={#MyAppPublisher}
DefaultDirName={autopf}\WordPdfSync
DefaultGroupName={#MyAppName}
OutputDir=..\dist\installer
OutputBaseFilename=WordPdfSync-Setup
ArchitecturesInstallIn64BitMode=x64
Compression=lzma
SolidCompression=yes
PrivilegesRequired=lowest

[Files]
Source: "..\dist\WordPdfSync\*"; DestDir: "{app}"; Flags: ignoreversion recursesubdirs createallsubdirs

[Icons]
Name: "{group}\WordPdfSync"; Filename: "{app}\{#MyAppExeName}"
Name: "{autodesktop}\WordPdfSync"; Filename: "{app}\{#MyAppExeName}"

[Run]
Filename: "{app}\{#MyAppExeName}"; Description: "Lancer WordPdfSync"; Flags: nowait postinstall skipifsilent

[UninstallDelete]
Type: filesandordirs; Name: "{app}"
