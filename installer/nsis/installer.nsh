; Custom NSIS hooks for the JARVIS installer.
; electron-builder performs the installation into %LOCALAPPDATA%\Programs\JARVIS
; (per-user by default, admin only when the user chooses an all-users location).
; Windows Installed Apps registration, shortcuts and the uninstaller are created
; by electron-builder from electron-builder.yml.

!macro customHeader
  BrandingText "JARVIS 2.0.0  ·  ClickLytics"
!macroend

!macro customInit
  ; Nothing global is modified on the system. All application data lives in
  ; %LOCALAPPDATA%\JARVIS and is preserved across upgrades and uninstall.
!macroend

!macro customInstall
  DetailPrint "Installing JARVIS AI Desktop Assistant by ClickLytics..."
!macroend

!macro customUnInstall
  ; User memories, notes, reminders, settings and downloaded models in
  ; %LOCALAPPDATA%\JARVIS are intentionally preserved. Users can delete personal
  ; data in the app: Settings > Privacy & Security > Delete all personal data.
  DetailPrint "Preserving JARVIS user data in %LOCALAPPDATA%\JARVIS..."
!macroend
