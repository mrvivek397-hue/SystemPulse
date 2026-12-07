#ifndef AppVersion
  #error AppVersion is required. Use scripts/Build-Windows.ps1.
#endif
#ifndef PayloadDir
  #error PayloadDir is required. Use scripts/Build-Windows.ps1.
#endif
#ifndef OutputPath
  #error OutputPath is required. Use scripts/Build-Windows.ps1.
#endif

[Setup]
AppId={{38A217F9-F405-4BEA-8F4E-DAC5376F84F1}
AppName=SystemPulse
AppVersion={#AppVersion}
AppVerName=SystemPulse {#AppVersion}
AppPublisher=SystemPulse
AppPublisherURL=https://github.com/mrvivek397-hue/SystemPulse
AppSupportURL=https://github.com/mrvivek397-hue/SystemPulse/issues
VersionInfoVersion={#AppVersion}.0
VersionInfoProductVersion={#AppVersion}
VersionInfoProductName=SystemPulse
DefaultDirName={localappdata}\Programs\SystemPulse
DefaultGroupName=SystemPulse
DisableProgramGroupPage=yes
UninstallDisplayIcon={app}\SystemPulse.exe
SetupIconFile=SystemPulse.ico
LicenseFile=..\LICENSE
OutputDir={#OutputPath}
OutputBaseFilename=SystemPulse-Setup-v{#AppVersion}
PrivilegesRequired=lowest
ArchitecturesAllowed=x64compatible
ArchitecturesInstallIn64BitMode=x64compatible
WizardStyle=modern
Compression=lzma2
SolidCompression=yes

[Languages]
Name: "english"; MessagesFile: "compiler:Default.isl"

[Tasks]
Name: "desktopicon"; Description: "Create a desktop shortcut"; GroupDescription: "Additional shortcuts:"; Flags: unchecked

[Files]
Source: "{#PayloadDir}\*"; DestDir: "{app}"; Flags: ignoreversion recursesubdirs createallsubdirs

[Icons]
Name: "{group}\SystemPulse"; Filename: "{app}\SystemPulse.exe"; WorkingDir: "{app}"; AppUserModelID: "SystemPulse.SystemPulse"
Name: "{autodesktop}\SystemPulse"; Filename: "{app}\SystemPulse.exe"; WorkingDir: "{app}"; Tasks: desktopicon; AppUserModelID: "SystemPulse.SystemPulse"

[Run]
Filename: "{app}\SystemPulse.exe"; Description: "Launch SystemPulse"; Flags: nowait postinstall skipifsilent
