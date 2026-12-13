#ifndef AppVer
  #define AppVer "0.0.0"
#endif
#ifndef Variant
  #define Variant ""
#endif

[Setup]
AppId={{6F0B2C54-7A6E-4C0B-9D53-2D1E5E0A9C11}
AppName=McUpdatePoc
AppVersion={#AppVer}
AppPublisher=Maria Cacau
PrivilegesRequired=lowest
DefaultDirName={localappdata}\Programs\McUpdatePoc
DisableProgramGroupPage=yes
DisableDirPage=yes
ArchitecturesInstallIn64BitMode=x64compatible
AppMutex=McUpdatePocMutex
CloseApplications=yes
Compression=lzma2
SolidCompression=yes
OutputDir={#OutDir}
OutputBaseFilename=McUpdatePoc-Setup-{#AppVer}{#Variant}

[Files]
Source: "{#DistDir}\*"; DestDir: "{app}"; Flags: ignoreversion recursesubdirs createallsubdirs

[Icons]
Name: "{userprograms}\McUpdatePoc"; Filename: "{app}\McUpdatePoc.exe"

[Run]
; Silent (update) runs relaunch the app; the interactive checkbox entry is skipped when silent.
Filename: "{app}\McUpdatePoc.exe"; Parameters: "--relaunched"; Flags: nowait skipifnotsilent
Filename: "{app}\McUpdatePoc.exe"; Flags: nowait postinstall skipifsilent

#ifdef WaitMutex
[Code]
// The old process may still be exiting when Setup starts: wait up to 15 s for its mutex to go away.
function InitializeSetup(): Boolean;
var
  Tries: Integer;
begin
  Tries := 0;
  while CheckForMutexes('McUpdatePocMutex') and (Tries < 150) do
  begin
    Sleep(100);
    Tries := Tries + 1;
  end;
  Result := True;
end;
#endif
