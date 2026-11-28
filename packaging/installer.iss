; Instalador do Level UP pro Windows (Inno Setup 6).
; Quem monta é o GitHub Actions, depois do PyInstaller gerar dist\LevelUP\.
; Na mão:  iscc /DMyAppVersion=1.0.0 packaging\installer.iss
;
; Instala só pro usuário atual (em %LOCALAPPDATA%\Programs\LevelUP), então não
; pede senha de administrador. O save fica em %APPDATA%\LevelUP, fora daqui:
; atualizar ou desinstalar nunca apaga o progresso.

#ifndef MyAppVersion
  #define MyAppVersion "0.0.0"
#endif
#define MyAppName "Level UP"
#define MyAppExe "LevelUP.exe"

[Setup]
AppId={{6F1C2B7E-3A54-4E8B-9C1D-7B2E5A9F4C10}
AppName={#MyAppName}
AppVersion={#MyAppVersion}
AppVerName={#MyAppName} {#MyAppVersion}
AppPublisher=Miguel Borges
AppPublisherURL=https://github.com/Mbpstroll/WIN-LevelUP
AppSupportURL=https://github.com/Mbpstroll/WIN-LevelUP/issues
DefaultDirName={autopf}\LevelUP
DefaultGroupName={#MyAppName}
DisableProgramGroupPage=yes
PrivilegesRequired=lowest
ArchitecturesAllowed=x64compatible
ArchitecturesInstallIn64BitMode=x64compatible
OutputDir=..\dist
OutputBaseFilename=LevelUP-Setup-{#MyAppVersion}
SetupIconFile=..\assets\levelup.ico
UninstallDisplayIcon={app}\{#MyAppExe}
UninstallDisplayName={#MyAppName}
Compression=lzma2/max
SolidCompression=yes
WizardStyle=modern
; fecha o Level UP se ele estiver aberto durante a atualização
CloseApplications=yes
RestartApplications=no

[Languages]
Name: "ptbr"; MessagesFile: "compiler:Languages\BrazilianPortuguese.isl"

[Tasks]
Name: "desktopicon"; Description: "Criar um atalho na área de trabalho"; GroupDescription: "Atalhos:"
Name: "autostart"; Description: "Abrir o Level UP sozinho ao ligar o computador"; GroupDescription: "Ao ligar o computador:"

[InstallDelete]
; numa atualização, apaga os arquivos do programa antigo antes de copiar os novos
; (o save fica em outra pasta e não é tocado)
Type: filesandordirs; Name: "{app}\_internal"

[Files]
Source: "..\dist\LevelUP\*"; DestDir: "{app}"; Flags: ignoreversion recursesubdirs createallsubdirs

[Icons]
Name: "{autoprograms}\{#MyAppName}"; Filename: "{app}\{#MyAppExe}"
Name: "{autodesktop}\{#MyAppName}"; Filename: "{app}\{#MyAppExe}"; Tasks: desktopicon

[Registry]
; "abrir ao ligar": a mesma entrada que a chave nas Configurações do app liga e desliga
Root: HKCU; Subkey: "Software\Microsoft\Windows\CurrentVersion\Run"; ValueType: string; ValueName: "LevelUP"; ValueData: """{app}\{#MyAppExe}"""; Flags: uninsdeletevalue; Tasks: autostart
; ao desinstalar, tira a entrada mesmo se ela foi ligada pelo app (e não pelo instalador)
Root: HKCU; Subkey: "Software\Microsoft\Windows\CurrentVersion\Run"; ValueType: none; ValueName: "LevelUP"; Flags: uninsdeletevalue dontcreatekey

[Run]
Filename: "{app}\{#MyAppExe}"; Description: "Abrir o Level UP agora"; Flags: nowait postinstall skipifsilent
