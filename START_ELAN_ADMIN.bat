@echo off
setlocal DisableDelayedExpansion
cd /d "%~dp0"
rem Compatibility alias for the same real ELAN launcher.
powershell.exe -NoProfile -File "%~dp0tools\start_elan_admin.ps1" %*
if errorlevel 1 pause
