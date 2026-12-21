; ============================================================================
; installer/SILENT-V2-Installer.iss — Inno Setup 6 Script for SILENT V2
; Generates the single redistributable Windows installer:
;   dist\SILENT-V2-Setup.exe
;
; Key Features:
;   - Bundles Python runtime, PyQt6, audio/vision DLLs, holographic assets,
;     and local mobile companion web templates from `dist\SILENT-V2\`.
;   - Installs application binaries under `{autopf}\SILENT V2` (`Program Files`).
;   - Stores mutable user configuration, DPAPI-encrypted API keys, and memory
;     separately under `%LOCALAPPDATA%\SILENT_V2`.
;   - Preserves user configuration and memory across application upgrades.
;   - Offers optional cleanup of `%LOCALAPPDATA%\SILENT_V2` only if the user
;     explicitly confirms during uninstallation.
; ============================================================================

#define MyAppName "SILENT V2"
#define MyAppFullTitle "SILENT V2 — Advanced AI Assistant"
#define MyAppVersion "2.5.0"
#define MyAppPublisher "SILENT V2 Engineering"
#define MyAppExeName "SILENT-V2.exe"

[Setup]
AppId={{8F94C17E-4D72-4B3A-9C81-51E27F02A914}
AppName={#MyAppName}
AppVersion={#MyAppVersion}
AppVerName={#MyAppFullTitle} {#MyAppVersion}
AppPublisher={#MyAppPublisher}
DefaultDirName={autopf}\{#MyAppName}
DefaultGroupName={#MyAppName}
AllowNoIcons=yes
OutputDir=..\dist
OutputBaseFilename=SILENT-V2-Setup
SetupIconFile=..\config\silent.ico
UninstallDisplayIcon={app}\{#MyAppExeName}
UninstallDisplayName={#MyAppFullTitle}
Compression=lzma2/ultra64
SolidCompression=yes
WizardStyle=modern
PrivilegesRequired=lowest
PrivilegesRequiredOverridesAllowed=dialog
ArchitecturesAllowed=x64compatible
ArchitecturesInstallIn64BitMode=x64compatible
CloseApplications=graceful
DisableDirPage=no
DisableProgramGroupPage=no

[Languages]
Name: "english"; MessagesFile: "compiler:Default.isl"

[Tasks]
Name: "desktopicon"; Description: "{cm:CreateDesktopIcon}"; GroupDescription: "{cm:AdditionalIcons}"

[Dirs]
; Create user-writable application data folders in %LOCALAPPDATA%\SILENT_V2
Name: "{localappdata}\SILENT_V2"; Flags: uninsneveruninstall
Name: "{localappdata}\SILENT_V2\config"; Flags: uninsneveruninstall
Name: "{localappdata}\SILENT_V2\memory"; Flags: uninsneveruninstall
Name: "{localappdata}\SILENT_V2\logs"; Flags: uninsneveruninstall

[Files]
; Package the entire PyInstaller one-folder distribution (`dist\SILENT-V2\*`)
; while strictly excluding any accidental user keys or developer logs.
Source: "..\dist\SILENT-V2\*"; DestDir: "{app}"; Flags: ignoreversion recursesubdirs createallsubdirs; Excludes: "api_keys.json,providers.json,.VaultSalt.bin,long_term.json,*.log,*.jsonl,.env"

[Icons]
Name: "{group}\{#MyAppName}"; Filename: "{app}\{#MyAppExeName}"; WorkingDir: "{app}"; IconFilename: "{app}\config\silent.ico"; Comment: "Launch {#MyAppFullTitle}"
Name: "{group}\Uninstall {#MyAppName}"; Filename: "{uninstallexe}"
Name: "{autodesktop}\{#MyAppName}"; Filename: "{app}\{#MyAppExeName}"; WorkingDir: "{app}"; IconFilename: "{app}\config\silent.ico"; Tasks: desktopicon; Comment: "Launch {#MyAppFullTitle}"

[Run]
Filename: "{app}\{#MyAppExeName}"; Description: "{cm:LaunchProgram,{#StringChange(MyAppName, '&', '&&')}}"; Flags: nowait postinstall skipifsilent

[Code]
procedure CurUninstallStepChanged(CurUninstallStep: TUninstallStep);
var
  UserDataPath: String;
begin
  if CurUninstallStep = usPostUninstall then
  begin
    UserDataPath := ExpandConstant('{localappdata}\SILENT_V2');
    if DirExists(UserDataPath) then
    begin
      if MsgBox('Would you also like to remove your personal SILENT V2 configuration, saved API keys, and local memory stored in ' + UserDataPath + '?' + #13#10 + #13#10 + 'Click No to keep your settings and memory for future upgrades.', mbConfirmation, MB_YESNO or MB_DEFBUTTON2) = IDYES then
      begin
        DelTree(UserDataPath, True, True, True);
      end;
    end;
  end;
end;
