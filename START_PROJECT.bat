@echo off
setlocal DisableDelayedExpansion
cd /d "%~dp0"
rem Real ELAN entry point. Windows handles any required UAC approval.
powershell.exe -NoProfile -File "%~dp0tools\start_elan_admin.ps1" %*
if errorlevel 1 (
  echo The ELAN application could not be opened. Read the error above.
  pause
  exit /b 1
)
