#ifndef AppVersion
  #define AppVersion "0.3.0"
#endif

[Setup]
AppId={{E32B0B54-CA53-48F9-9DE4-0E6F3C420AC1}
AppName=PlanGuard
AppVersion={#AppVersion}
AppPublisher=PlanGuard contributors
DefaultDirName={localappdata}\Programs\PlanGuard
DefaultGroupName=PlanGuard
DisableProgramGroupPage=yes
PrivilegesRequired=lowest
OutputDir=..\..\dist
OutputBaseFilename=PlanGuard-Setup
Compression=lzma
SolidCompression=yes
WizardStyle=modern
UninstallDisplayIcon={app}\PlanGuard.exe
ChangesEnvironment=yes
CloseApplications=no

[Files]
Source: "..\..\dist\PlanGuard.exe"; DestDir: "{app}"; Flags: ignoreversion

Source: "..\\..\\dist\\PlanGuard-GUI.exe"; DestDir: "{app}"; Flags: ignoreversion

[Tasks]
Name: "desktopicon"; Description: "Создать ярлык на рабочем столе"; GroupDescription: "Дополнительные ярлыки:"

[Icons]
Name: "{group}\\PlanGuard"; Filename: "{app}\\PlanGuard-GUI.exe"
Name: "{autodesktop}\\PlanGuard"; Filename: "{app}\\PlanGuard-GUI.exe"; Tasks: desktopicon

[Code]
function NormalizePathEntry(Value: string): string;
begin
  Result := Lowercase(Trim(Value));
  while (Length(Result) > 0) and
    ((Result[Length(Result)] = '\') or (Result[Length(Result)] = '/')) do
    Delete(Result, Length(Result), 1);
end;

function PathContainsEntry(ExistingPath, Entry: string): Boolean;
var
  Remaining, CurrentEntry: string;
  SeparatorPosition: Integer;
begin
  Remaining := ExistingPath;
  while True do
  begin
    SeparatorPosition := Pos(';', Remaining);
    if SeparatorPosition = 0 then
    begin
      CurrentEntry := Remaining;
      Remaining := '';
    end
    else
    begin
      CurrentEntry := Copy(Remaining, 1, SeparatorPosition - 1);
      Delete(Remaining, 1, SeparatorPosition);
    end;

    if NormalizePathEntry(CurrentEntry) = NormalizePathEntry(Entry) then
    begin
      Result := True;
      Exit;
    end;

    if Remaining = '' then
    begin
      Result := False;
      Exit;
    end;
  end;
end;

procedure AddInstallDirectoryToUserPath;
var
  ExistingPath, InstallPath: string;
begin
  InstallPath := ExpandConstant('{app}');
  if not RegQueryStringValue(HKEY_CURRENT_USER, 'Environment', 'Path', ExistingPath) then
    ExistingPath := '';

  if not PathContainsEntry(ExistingPath, InstallPath) then
  begin
    if ExistingPath <> '' then
      ExistingPath := ExistingPath + ';';
    ExistingPath := ExistingPath + InstallPath;
    if not RegWriteExpandStringValue(HKEY_CURRENT_USER, 'Environment', 'Path', ExistingPath) then
      RaiseException('Could not update the current user PATH environment variable.');
  end;
end;

procedure RemoveInstallDirectoryFromUserPath;
var
  ExistingPath, Remaining, CurrentEntry, UpdatedPath, InstallPath: string;
  SeparatorPosition: Integer;
begin
  if not RegQueryStringValue(HKEY_CURRENT_USER, 'Environment', 'Path', ExistingPath) then
    Exit;

  InstallPath := ExpandConstant('{app}');
  Remaining := ExistingPath;
  UpdatedPath := '';
  while Remaining <> '' do
  begin
    SeparatorPosition := Pos(';', Remaining);
    if SeparatorPosition = 0 then
    begin
      CurrentEntry := Remaining;
      Remaining := '';
    end
    else
    begin
      CurrentEntry := Copy(Remaining, 1, SeparatorPosition - 1);
      Delete(Remaining, 1, SeparatorPosition);
    end;

    if NormalizePathEntry(CurrentEntry) <> NormalizePathEntry(InstallPath) then
    begin
      if UpdatedPath <> '' then
        UpdatedPath := UpdatedPath + ';';
      UpdatedPath := UpdatedPath + CurrentEntry;
    end;
  end;

  if UpdatedPath = '' then
    RegDeleteValue(HKEY_CURRENT_USER, 'Environment', 'Path')
  else
    RegWriteExpandStringValue(HKEY_CURRENT_USER, 'Environment', 'Path', UpdatedPath);
end;

procedure CurStepChanged(CurStep: TSetupStep);
begin
  if CurStep = ssPostInstall then
    AddInstallDirectoryToUserPath;
end;

procedure CurUninstallStepChanged(CurUninstallStep: TUninstallStep);
begin
  if CurUninstallStep = usUninstall then
    RemoveInstallDirectoryFromUserPath;
end;
