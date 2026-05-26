; Price Tracker — standalone NSIS installer.
;
; Wraps the PyInstaller onedir output (app/backend/dist/PriceTracker/) into
; a Windows installer with a Start Menu shortcut and an uninstaller. Invoked
; by scripts/build-backend.ps1.

!define APPNAME       "Price Tracker"
!define COMPANY       "Price Tracker"
!define VERSION       "0.1.0"
!define EXENAME       "PriceTracker.exe"
!define INSTALLERNAME "PriceTracker_${VERSION}_x64-setup.exe"

; Inputs supplied via /D on the command line.
;   /DSOURCE_DIR=<absolute path to PyInstaller onedir output>
;   /DOUTPUT_DIR=<absolute path where the installer .exe should land>
;   /DICON_FILE=<absolute path to icon.ico>
!ifndef SOURCE_DIR
  !error "SOURCE_DIR not defined. Pass /DSOURCE_DIR=... on the makensis command line."
!endif
!ifndef OUTPUT_DIR
  !error "OUTPUT_DIR not defined."
!endif

Unicode true
SetCompressor /SOLID lzma

Name "${APPNAME}"
OutFile "${OUTPUT_DIR}\${INSTALLERNAME}"
InstallDir "$LOCALAPPDATA\Programs\${APPNAME}"
InstallDirRegKey HKCU "Software\${COMPANY}\${APPNAME}" "InstallDir"
RequestExecutionLevel user
ShowInstDetails show
ShowUninstDetails show

!ifdef ICON_FILE
  Icon "${ICON_FILE}"
!endif

!include "MUI2.nsh"

!define MUI_ABORTWARNING
!ifdef ICON_FILE
  !define MUI_ICON   "${ICON_FILE}"
  !define MUI_UNICON "${ICON_FILE}"
!endif

!insertmacro MUI_PAGE_WELCOME
!insertmacro MUI_PAGE_DIRECTORY
!insertmacro MUI_PAGE_INSTFILES
!define MUI_FINISHPAGE_RUN "$INSTDIR\${EXENAME}"
!define MUI_FINISHPAGE_RUN_TEXT "Launch ${APPNAME} now"
!insertmacro MUI_PAGE_FINISH

!insertmacro MUI_UNPAGE_CONFIRM
!insertmacro MUI_UNPAGE_INSTFILES

!insertmacro MUI_LANGUAGE "English"

Section "Install"
  SetOutPath "$INSTDIR"
  File /r "${SOURCE_DIR}\*.*"

  ; Start Menu shortcut.
  CreateDirectory "$SMPROGRAMS\${APPNAME}"
  CreateShortcut "$SMPROGRAMS\${APPNAME}\${APPNAME}.lnk" "$INSTDIR\${EXENAME}" "" "$INSTDIR\${EXENAME}" 0
  CreateShortcut "$SMPROGRAMS\${APPNAME}\Uninstall ${APPNAME}.lnk" "$INSTDIR\Uninstall.exe"

  ; Register with Add/Remove Programs.
  WriteRegStr HKCU "Software\${COMPANY}\${APPNAME}" "InstallDir" "$INSTDIR"
  WriteRegStr HKCU "Software\${COMPANY}\${APPNAME}" "Version"    "${VERSION}"
  WriteRegStr HKCU "Software\Microsoft\Windows\CurrentVersion\Uninstall\${APPNAME}" "DisplayName"     "${APPNAME}"
  WriteRegStr HKCU "Software\Microsoft\Windows\CurrentVersion\Uninstall\${APPNAME}" "DisplayVersion"  "${VERSION}"
  WriteRegStr HKCU "Software\Microsoft\Windows\CurrentVersion\Uninstall\${APPNAME}" "DisplayIcon"     "$INSTDIR\${EXENAME}"
  WriteRegStr HKCU "Software\Microsoft\Windows\CurrentVersion\Uninstall\${APPNAME}" "Publisher"       "${COMPANY}"
  WriteRegStr HKCU "Software\Microsoft\Windows\CurrentVersion\Uninstall\${APPNAME}" "UninstallString" '"$INSTDIR\Uninstall.exe"'
  WriteRegDWORD HKCU "Software\Microsoft\Windows\CurrentVersion\Uninstall\${APPNAME}" "NoModify" 1
  WriteRegDWORD HKCU "Software\Microsoft\Windows\CurrentVersion\Uninstall\${APPNAME}" "NoRepair" 1

  WriteUninstaller "$INSTDIR\Uninstall.exe"
SectionEnd

Section "Uninstall"
  Delete "$SMPROGRAMS\${APPNAME}\${APPNAME}.lnk"
  Delete "$SMPROGRAMS\${APPNAME}\Uninstall ${APPNAME}.lnk"
  RMDir  "$SMPROGRAMS\${APPNAME}"

  RMDir /r "$INSTDIR"

  DeleteRegKey HKCU "Software\${COMPANY}\${APPNAME}"
  DeleteRegKey HKCU "Software\Microsoft\Windows\CurrentVersion\Uninstall\${APPNAME}"
SectionEnd
