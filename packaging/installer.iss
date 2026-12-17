; 语音助手 Inno Setup 安装脚本（当前用户安装，中文向导）

#define MyAppName "语音助手"
#define MyAppVersion "0.1.0"
#define MyAppPublisher "VoiceAssistant"
#define MyAppExeName "VoiceAssistant.exe"
#define MyAppDirName "VoiceAssistant"

[Setup]
AppId={{6C8B2F1E-3A47-4D9B-9F52-8E1D7A4C5B90}
AppName={#MyAppName}
AppVersion={#MyAppVersion}
AppVerName={#MyAppName} {#MyAppVersion}
AppPublisher={#MyAppPublisher}
DefaultDirName={localappdata}\Programs\{#MyAppDirName}
DefaultGroupName={#MyAppName}
DisableProgramGroupPage=yes
PrivilegesRequired=lowest
OutputDir=..\dist\installer
OutputBaseFilename=VoiceAssistant-Setup-{#MyAppVersion}
Compression=lzma2
SolidCompression=yes
WizardStyle=modern
UninstallDisplayName={#MyAppName}
UninstallDisplayIcon={app}\{#MyAppExeName}
ArchitecturesAllowed=x64
ArchitecturesInstallIn64BitMode=x64

[Languages]
Name: "chinesesimplified"; MessagesFile: "languages\ChineseSimplified.isl"

[Tasks]
Name: "desktopicon"; Description: "创建桌面快捷方式"; GroupDescription: "附加任务："; Flags: checkedonce

[Files]
Source: "..\dist\VoiceAssistant\*"; DestDir: "{app}"; Flags: ignoreversion recursesubdirs createallsubdirs

[Icons]
Name: "{group}\{#MyAppName}"; Filename: "{app}\{#MyAppExeName}"
Name: "{group}\卸载 {#MyAppName}"; Filename: "{uninstallexe}"
Name: "{autodesktop}\{#MyAppName}"; Filename: "{app}\{#MyAppExeName}"; Tasks: desktopicon

[Run]
Filename: "{app}\{#MyAppExeName}"; Description: "立即启动 {#MyAppName}"; Flags: nowait postinstall skipifsilent

[Code]
function InitializeUninstall(): Boolean;
var
  DeleteUserData: Boolean;
begin
  Result := True;
  RegDeleteValue(HKEY_CURRENT_USER, 'Software\Microsoft\Windows\CurrentVersion\Run', 'VoiceAssistant');
  DeleteUserData := False;
  if not UninstallSilent then
  begin
    if MsgBox('是否同时删除语音助手的用户设置与日志（含加密保存的 API Key）？' + #13#10 +
              '选择“否”将保留，重新安装后设置仍可继续使用。', mbConfirmation, MB_YESNO or MB_DEFBUTTON2) = IDYES then
      DeleteUserData := True;
  end;
  if DeleteUserData then
    DelTree(ExpandConstant('{userappdata}\VoiceAssistant'), True, True, True);
end;
