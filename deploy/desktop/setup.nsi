Unicode true
!include "MUI2.nsh"
!include "x64.nsh"
!include "FileFunc.nsh"
!define APP "智历 SmartResume"
!define REG "Software\Microsoft\Windows\CurrentVersion\Uninstall\SmartResumeDesktop"
Name "${APP}"
OutFile "..\..\.local\desk\SmartResume-1.2.2-Windows-x64-Setup.exe"
InstallDir "$LOCALAPPDATA\Programs\SmartResume"
RequestExecutionLevel user
SetCompressor zlib
Icon "..\..\.local\desk\mark.ico"
UninstallIcon "..\..\.local\desk\mark.ico"
BrandingText "SmartResume 1.2.2"
VIProductVersion "1.2.2.0"
VIAddVersionKey "ProductName" "SmartResume"
VIAddVersionKey "FileVersion" "1.2.2"
VIAddVersionKey "FileDescription" "智历 Windows 桌面版安装程序"
VIAddVersionKey "LegalCopyright" "SmartResume"
!define MUI_ABORTWARNING
!define MUI_WELCOMEPAGE_TITLE "欢迎安装智历 SmartResume"
!define MUI_WELCOMEPAGE_TEXT "让每一份简历，更接近理想岗位。$\r$\n$\r$\n本程序将为当前用户安装智历和内置运行环境，无需 Docker。请预留 3 GB 空间，使用 Windows 10/11 x64 和 Microsoft Edge WebView2 运行时。$\r$\n$\r$\n安装后请注册本机账号。模型与 API Key 可在工作台设置。"
!insertmacro MUI_PAGE_WELCOME
!insertmacro MUI_PAGE_INSTFILES
!define MUI_FINISHPAGE_RUN "$INSTDIR\SmartResume.exe"
!insertmacro MUI_PAGE_FINISH
!define MUI_UNCONFIRMPAGE_TEXT_TOP "卸载程序将移除智历的运行文件和快捷方式。个人数据和配置将保留在当前用户的 SmartResumeDesktop 目录。"
!insertmacro MUI_UNPAGE_CONFIRM
!insertmacro MUI_UNPAGE_INSTFILES
!insertmacro MUI_LANGUAGE "SimpChinese"

!macro NotRunning
  System::Call 'kernel32::OpenMutexW(i 0x100000,i 0,w "Local\SmartResumeDesktop.1")p.r0'
  StrCmp $0 0 free
  MessageBox MB_ICONSTOP|MB_OK "请先关闭智历窗口后重试。" /SD IDOK
  Abort
  free:
!macroend

Function .onInit
  ${IfNot} ${RunningX64}
    MessageBox MB_ICONSTOP|MB_OK "需要 Windows x64。" /SD IDOK
    Abort
  ${EndIf}
  !insertmacro NotRunning
FunctionEnd
Function un.onInit
  !insertmacro NotRunning
FunctionEnd

Section "SmartResume"
  SetOutPath "$INSTDIR"
  File /r "..\..\.local\desk\image\*"
  WriteUninstaller "$INSTDIR\Uninstall.exe"
  ${GetParameters} $0
  ClearErrors
  ${GetOptions} $0 "/PORTABLE" $1
  IfErrors integrate
  FileOpen $2 "$INSTDIR\portable.flag" w
  FileClose $2
  Goto done
  integrate:
  CreateShortcut "$DESKTOP\智历 SmartResume.lnk" "$INSTDIR\SmartResume.exe"
  CreateShortcut "$SMPROGRAMS\智历 SmartResume.lnk" "$INSTDIR\SmartResume.exe"
  WriteRegStr HKCU "${REG}" "DisplayName" "${APP}"
  WriteRegStr HKCU "${REG}" "DisplayVersion" "1.2.2"
  WriteRegStr HKCU "${REG}" "DisplayIcon" "$INSTDIR\SmartResume.exe"
  WriteRegStr HKCU "${REG}" "UninstallString" '"$INSTDIR\Uninstall.exe"'
  done:
SectionEnd

Section "Uninstall"
  IfFileExists "$INSTDIR\portable.flag" files
  Delete "$DESKTOP\智历 SmartResume.lnk"
  Delete "$SMPROGRAMS\智历 SmartResume.lnk"
  DeleteRegKey HKCU "${REG}"
  files:
  Delete "$INSTDIR\portable.flag"
  !include "..\..\.local\desk\uninstall.nsh"
  Delete "$INSTDIR\Uninstall.exe"
  RMDir "$INSTDIR"
SectionEnd
