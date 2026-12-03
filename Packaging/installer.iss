; Inno Setup script for the Carters Lake Game Hub demo installer.
; Compile with build_installer.ps1 (passes /DAppVersion, /DBuildStamp, /DBuildFile).
#ifndef AppVersion
  #define AppVersion "0.1.0"
#endif
#ifndef BuildStamp
  #define BuildStamp "unknown"
#endif
#ifndef BuildFile
  #define BuildFile "dev"
#endif
#define RepoUrl "https://github.com/Nkrohmer/Carters-Lake-Game-Hub"

[Setup]
AppId={{3E7B1C52-8A94-4F0D-B6E1-5D2C9A47F013}
AppName=Carters Lake Game Hub
AppVersion={#AppVersion} (updated {#BuildStamp})
VersionInfoVersion={#AppVersion}
VersionInfoProductVersion={#AppVersion}
VersionInfoDescription=Carters Lake Game Hub installer {#AppVersion} (updated {#BuildStamp})
AppPublisher=Carters Lake Capstone
; Not Program Files: the Hub writes scores/analytics/password next to its code.
DefaultDirName={sd}\CartersLakeHub
DefaultGroupName=Carters Lake Game Hub
PrivilegesRequired=admin
; The packaged Hub is 64-bit Windows 10+ only; refuse anything else up front.
MinVersion=10.0
ArchitecturesAllowed=x64compatible
ArchitecturesInstallIn64BitMode=x64compatible
; Block a second Setup running at the same time (double-click, Update + Repair).
SetupMutex=CartersLakeHubSetupMutex
; Writes a Setup log to %TEMP% (Setup Log yyyy-mm-dd #nnn.txt) for debugging.
SetupLogging=yes
OutputDir=output
OutputBaseFilename=CartersLakeHubSetup_v{#AppVersion}_{#BuildFile}
Compression=lzma2/ultra64
SolidCompression=yes
DisableProgramGroupPage=yes
WizardStyle=modern
; Updating while the Hub is open: offer to close it.
CloseApplications=yes
CloseApplicationsFilter=Hub.exe
RestartApplications=no
UninstallDisplayName=Carters Lake Game Hub

[Tasks]
Name: "desktopicon"; Description: "Put 'Launch Hub' and 'Hub Files' shortcuts on the desktop"
Name: "autostart"; Description: "Start the Hub automatically when Windows starts"
Name: "noedgeswipe"; Description: "Kiosk: disable touchscreen edge swipes (Action Center, task switcher)"
Name: "nosleep"; Description: "Kiosk: never sleep or turn off the display"

[Dirs]
; Users can write everything under {app}: data (incl. reports), passwords, Games, Default Images.
Name: "{app}"; Permissions: users-modify
; Games is never touched by Repair or Uninstall (not in [Files] or [UninstallDelete]).
Name: "{app}\Documentation"
Name: "{app}\Games"; Permissions: users-modify; Flags: uninsneveruninstall
Name: "{app}\_internal\data"; Permissions: users-modify
Name: "{app}\_internal\data\leaderboards"; Permissions: users-modify
Name: "{app}\_internal\data\reports"; Permissions: users-modify
; Rangers add approved replacement artwork here from the Hub.
Name: "{app}\_internal\assets\Default Images"; Permissions: users-modify

[Files]
Source: "dist\Hub\*"; DestDir: "{app}"; Excludes: "admin_panel_password.txt"; Flags: recursesubdirs createallsubdirs ignoreversion
; The admin password file lives in the install folder next to Hub.exe so it is easy
; to find. Only written when missing, so Update/Repair never reset a changed password.
; An older install kept it in _internal: carry that one over first.
Source: "{app}\_internal\admin_panel_password.txt"; DestDir: "{app}"; Flags: external onlyifdoesntexist skipifsourcedoesntexist
Source: "dist\Hub\_internal\admin_panel_password.txt"; DestDir: "{app}"; Flags: onlyifdoesntexist
Source: "kiosk_power.ps1"; DestDir: "{app}\_internal"; Flags: ignoreversion
; Developer docs: the plain-text guides plus the example files only.
Source: "..\Documentation\*.txt"; DestDir: "{app}\Documentation"; Flags: ignoreversion skipifsourcedoesntexist
Source: "..\Documentation\Examples\*"; DestDir: "{app}\Documentation\Examples"; Flags: ignoreversion skipifsourcedoesntexist recursesubdirs
Source: "INSTRUCTIONS.txt"; DestDir: "{app}"; Flags: ignoreversion
; Extra copy for the wizard's instructions page (not installed).
Source: "INSTRUCTIONS.txt"; DestDir: "{tmp}"; Flags: dontcopy

[INI]
; Link to the project source for future developers.
Filename: "{app}\Documentation\Project Source Code (GitHub).url"; Section: "InternetShortcut"; Key: "URL"; String: "{#RepoUrl}"; Flags: uninsdeletesection

[Icons]
Name: "{group}\Launch Hub"; Filename: "{app}\Hub.exe"; WorkingDir: "{app}"
Name: "{autodesktop}\Launch Hub"; Filename: "{app}\Hub.exe"; WorkingDir: "{app}"; Tasks: desktopicon
Name: "{autodesktop}\Hub Files"; Filename: "{app}"; Tasks: desktopicon

[Registry]
Root: HKLM; Subkey: "SOFTWARE\Microsoft\Windows\CurrentVersion\Run"; ValueType: string; ValueName: "CartersLakeHub"; ValueData: """{app}\Hub.exe"""; Tasks: autostart
Root: HKLM; Subkey: "SOFTWARE\Policies\Microsoft\Windows\EdgeUI"; ValueType: dword; ValueName: "AllowEdgeSwipe"; ValueData: 0; Tasks: noedgeswipe
; Both values above are removed by the uninstaller only if the user chooses to revert settings (see [Code]).

[Run]
Filename: "{sys}\WindowsPowerShell\v1.0\powershell.exe"; Parameters: "-NoProfile -ExecutionPolicy Bypass -File ""{app}\_internal\kiosk_power.ps1"" -Action apply"; Flags: runhidden; Tasks: nosleep
Filename: "{app}\Hub.exe"; Description: "Launch the Hub now"; WorkingDir: "{app}"; Flags: postinstall nowait skipifsilent unchecked

[UninstallDelete]
; Runtime-created data (scores, analytics, reports) is not tracked by the installer.
Type: filesandordirs; Name: "{app}\_internal"
Type: filesandordirs; Name: "{app}\Documentation"
Type: filesandordirs; Name: "{app}\Logs"

[Code]
// ---- Instructions page: user must tick a box before continuing ----
var
  InstructionsPage: TWizardPage;
  ConfirmBox: TNewCheckBox;

procedure ConfirmBoxClick(Sender: TObject);
begin
  WizardForm.NextButton.Enabled := ConfirmBox.Checked;
end;

procedure InitializeWizard();
var
  Memo: TNewMemo;
  Path: String;
begin
  InstructionsPage := CreateCustomPage(wpSelectTasks,
    'Game files - important',
    'Please read where to put the game folders.');

  Memo := TNewMemo.Create(InstructionsPage);
  Memo.Parent := InstructionsPage.Surface;
  Memo.Left := 0;
  Memo.Top := 0;
  Memo.Width := InstructionsPage.SurfaceWidth;
  Memo.Height := InstructionsPage.SurfaceHeight - ScaleY(32);
  Memo.ReadOnly := True;
  Memo.ScrollBars := ssVertical;
  Memo.WordWrap := True;
  ExtractTemporaryFile('INSTRUCTIONS.txt');
  Memo.Lines.LoadFromFile(ExpandConstant('{tmp}\INSTRUCTIONS.txt'));

  ConfirmBox := TNewCheckBox.Create(InstructionsPage);
  ConfirmBox.Parent := InstructionsPage.Surface;
  ConfirmBox.Left := 0;
  ConfirmBox.Top := InstructionsPage.SurfaceHeight - ScaleY(24);
  ConfirmBox.Width := InstructionsPage.SurfaceWidth;
  ConfirmBox.Caption := 'I understand where the game folders need to be copied.';
  ConfirmBox.OnClick := @ConfirmBoxClick;
end;

procedure CurPageChanged(CurPageID: Integer);
begin
  if CurPageID = InstructionsPage.ID then
    WizardForm.NextButton.Enabled := ConfirmBox.Checked
  else
    WizardForm.NextButton.Enabled := True;
end;

// ---- Repair = clean reinstall: delete old program files, keep data and Games ----
var
  RepairMode: Boolean;

// Close Hub.exe (and its Exit Game overlay, which is the same exe) so its files
// can be replaced or deleted. No /T: a game the Hub started is left running.
procedure StopHub();
var
  RC: Integer;
begin
  Exec(ExpandConstant('{sys}\taskkill.exe'), '/F /IM Hub.exe', '', SW_HIDE, ewWaitUntilTerminated, RC);
  Sleep(1000);
end;

// Delete everything in assets\ except the Default Images folder (Rangers add
// artwork there; the new version's shipped images are copied back afterwards).
procedure RemoveOldAssets(AssetsDir: String);
var
  Name: String;
  FindRec: TFindRec;
begin
  if FindFirst(AssetsDir + '\*', FindRec) then
  try
    repeat
      Name := FindRec.Name;
      if (Name = '.') or (Name = '..') then Continue;
      if CompareText(Name, 'Default Images') = 0 then Continue;
      if FindRec.Attributes and FILE_ATTRIBUTE_DIRECTORY <> 0 then
        DelTree(AssetsDir + '\' + Name, True, True, True)
      else
        DeleteFile(AssetsDir + '\' + Name);
    until not FindNext(FindRec);
  finally
    FindClose(FindRec);
  end;
end;

procedure RemoveOldProgramFiles();
var
  Root, Name: String;
  FindRec: TFindRec;
begin
  // Safety: only clean a folder that really holds a Hub install.
  if not FileExists(ExpandConstant('{app}\Hub.exe')) and
     not DirExists(ExpandConstant('{app}\_internal')) then Exit;
  DeleteFile(ExpandConstant('{app}\Hub.exe'));
  DelTree(ExpandConstant('{app}\Documentation'), True, True, True);
  Root := ExpandConstant('{app}\_internal');
  if FindFirst(Root + '\*', FindRec) then
  try
    repeat
      Name := FindRec.Name;
      if (Name = '.') or (Name = '..') then Continue;
      // Keep scores, analytics, reports (data\reports), settings and the admin password.
      if (CompareText(Name, 'data') = 0) or
         (CompareText(Name, 'admin_panel_password.txt') = 0) then Continue;
      // Keep Rangers' Default Images; replace the rest of assets.
      if CompareText(Name, 'assets') = 0 then
      begin
        RemoveOldAssets(Root + '\assets');
        Continue;
      end;
      if FindRec.Attributes and FILE_ATTRIBUTE_DIRECTORY <> 0 then
        DelTree(Root + '\' + Name, True, True, True)
      else
        DeleteFile(Root + '\' + Name);
    until not FindNext(FindRec);
  finally
    FindClose(FindRec);
  end;
end;

procedure CurStepChanged(CurStep: TSetupStep);
begin
  if (CurStep = ssInstall) and RepairMode then
  begin
    StopHub();
    RemoveOldProgramFiles();
  end;
  // The password file now lives next to Hub.exe. Remove the old _internal copy
  // (already carried over above) so nobody edits the wrong one.
  if (CurStep = ssPostInstall) and FileExists(ExpandConstant('{app}\admin_panel_password.txt')) then
    DeleteFile(ExpandConstant('{app}\_internal\admin_panel_password.txt'));
  // Antivirus sometimes quarantines a new unsigned exe right after it is copied.
  if (CurStep = ssPostInstall) and not FileExists(ExpandConstant('{app}\Hub.exe')) then
    SuppressibleMsgBox(
      'Hub.exe is missing after install. Antivirus software may have removed it.' + #13#10 +
      'Allow it in your antivirus (or add C:\CartersLakeHub to its exclusions) and run this installer again with Repair.',
      mbError, MB_OK, IDOK);
end;

// Build stamp ("2026-11-04 00:29") from a DisplayVersion like "0.1.0 (updated 2026-11-04 00:29)".
function StampOf(Display: String): String;
var
  P: Integer;
begin
  P := Pos('(updated ', Display);
  if P = 0 then Result := '' else Result := Copy(Display, P + 9, Length(Display) - P - 9);
end;

// Running Setup on a machine that already has the Hub offers Update (or Repair
// when it is the same build) and Uninstall. Both Update and Repair are a clean
// reinstall of the program files that keeps Games, scores, settings and password.
function InitializeSetup(): Boolean;
var
  UninstallString, Installed, ThisBuild, Action, Detail: String;
  ResultCode: Integer;
  Labels: array of String;
begin
  Result := True;
  if not RegQueryStringValue(HKLM,
      'Software\Microsoft\Windows\CurrentVersion\Uninstall\{3E7B1C52-8A94-4F0D-B6E1-5D2C9A47F013}_is1',
      'UninstallString', UninstallString) then Exit;  // fresh install
  // Stale registry entry (install folder was deleted by hand): treat as fresh.
  if not FileExists(RemoveQuotes(UninstallString)) then Exit;

  RepairMode := True;  // existing install: always replace old program files
  if WizardSilent then Exit;

  ThisBuild := '{#AppVersion} (updated {#BuildStamp})';
  if not RegQueryStringValue(HKLM,
      'Software\Microsoft\Windows\CurrentVersion\Uninstall\{3E7B1C52-8A94-4F0D-B6E1-5D2C9A47F013}_is1',
      'DisplayVersion', Installed) then Installed := 'unknown';

  if Installed = ThisBuild then
  begin
    Action := 'Repair';
    Detail := 'Reinstall this same version';
  end
  else if (StampOf(Installed) <> '') and (StampOf(Installed) > StampOf(ThisBuild)) then
  begin
    Action := 'Install older version';
    Detail := 'Replace the installed version with this OLDER one';
  end
  else
  begin
    Action := 'Update';
    Detail := 'Install this newer version';
  end;

  SetArrayLength(Labels, 3);
  Labels[0] := Action + #13#10 + Detail;
  Labels[1] := 'Uninstall'#13#10'Remove the Hub from this PC';
  Labels[2] := 'Cancel';
  begin
    case TaskDialogMsgBox(
        'Carters Lake Game Hub is already installed',
        'Installed:  ' + Installed + #13#10 +
        'This installer:  ' + ThisBuild + #13#10 + #13#10 +
        Action + ' removes the old Hub program files and installs fresh ones. Your scores, analytics, settings, admin password and Games folder are kept.' + #13#10 +
        'Uninstall removes the Hub, including its scores and analytics. The Games folder is left in place.',
        mbInformation, MB_YESNOCANCEL,
        Labels, 0) of
      IDYES: Result := True;
      IDNO:
        begin
          if not Exec(RemoveQuotes(UninstallString), '', '', SW_SHOW, ewWaitUntilTerminated, ResultCode) then
            MsgBox('Could not start the uninstaller. Use Windows Settings > Apps to remove Carters Lake Game Hub.', mbError, MB_OK);
          Result := False;
        end;
    else
      Result := False;
    end;
  end;
end;

// ---- Uninstall: offer to revert the Windows settings the installer changed ----
var
  RevertSettings: Boolean;

function InitializeUninstall(): Boolean;
begin
  Result := True;
  RevertSettings := True;  // default: revert (also for silent uninstalls)
  if UninstallSilent then Exit;
  RevertSettings := MsgBox(
    'Also revert the Windows settings changed by this installer?' + #13#10 + #13#10 +
    '  - Start the Hub automatically at Windows startup' + #13#10 +
    '  - Touchscreen edge-swipe policy' + #13#10 +
    '  - Sleep / display / hibernate timeouts (restored to their previous values)' + #13#10 + #13#10 +
    'Uninstalling also deletes the Hub''s scores, analytics and reports.' + #13#10 +
    'Your Games folder is not touched either way.',
    mbConfirmation, MB_YESNO) = IDYES;
end;

procedure CurUninstallStepChanged(CurUninstallStep: TUninstallStep);
var
  ResultCode: Integer;
begin
  if CurUninstallStep = usUninstall then
  begin
    StopHub();  // a running Hub would lock its files and block the delete
    if RevertSettings then
    begin
      RegDeleteValue(HKLM, 'SOFTWARE\Microsoft\Windows\CurrentVersion\Run', 'CartersLakeHub');
      RegDeleteValue(HKLM, 'SOFTWARE\Policies\Microsoft\Windows\EdgeUI', 'AllowEdgeSwipe');
      RegDeleteKeyIfEmpty(HKLM, 'SOFTWARE\Policies\Microsoft\Windows\EdgeUI');
      // The script is deleted with _internal later, so run it now (if still there).
      if FileExists(ExpandConstant('{app}\_internal\kiosk_power.ps1')) then
        Exec(ExpandConstant('{sys}\WindowsPowerShell\v1.0\powershell.exe'),
          '-NoProfile -ExecutionPolicy Bypass -File "' + ExpandConstant('{app}\_internal\kiosk_power.ps1') + '" -Action restore',
          '', SW_HIDE, ewWaitUntilTerminated, ResultCode);
    end;
  end;
end;
