; Inno Setup script: builds SpectraFind-Setup-Windows.exe from the PyInstaller output in dist\SpectraFind
#define AppVersion GetEnv("SPECTRAFIND_VERSION")
#if AppVersion == ""
  #define AppVersion "3.16.0"
#endif

[Setup]
AppId={{6F1C2B7E-5A4D-4E61-9C2B-3D8A7F21C0E4}
AppName=SpectraFind
AppVersion={#AppVersion}
AppPublisher=Ayudyog Private Limited
AppPublisherURL=https://github.com/Ayudyog-10/spectrafind
AppCopyright=(c) 2026 Ayudyog Private Limited. SpectraFind is a trademark of Ayudyog Private Limited.
DefaultDirName={autopf}\SpectraFind
DefaultGroupName=SpectraFind
PrivilegesRequiredOverridesAllowed=dialog
LicenseFile=..\..\EULA.txt
SetupIconFile=..\..\LOGO.ico
UninstallDisplayIcon={app}\SpectraFind.exe
OutputDir=..\..\dist
OutputBaseFilename=SpectraFind-Setup-Windows
Compression=lzma2/max
SolidCompression=yes
WizardStyle=modern
ArchitecturesAllowed=x64compatible
ArchitecturesInstallIn64BitMode=x64compatible

[Tasks]
Name: "desktopicon"; Description: "Create a desktop shortcut"; GroupDescription: "Shortcuts:"

[Files]
Source: "..\..\dist\SpectraFind\*"; DestDir: "{app}"; Flags: ignoreversion recursesubdirs createallsubdirs

[Icons]
Name: "{group}\SpectraFind"; Filename: "{app}\SpectraFind.exe"
Name: "{group}\Uninstall SpectraFind"; Filename: "{uninstallexe}"
Name: "{autodesktop}\SpectraFind"; Filename: "{app}\SpectraFind.exe"; Tasks: desktopicon

[Run]
Filename: "{app}\SpectraFind.exe"; Description: "Start SpectraFind"; Flags: nowait postinstall skipifsilent
