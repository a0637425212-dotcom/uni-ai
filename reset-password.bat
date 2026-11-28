@echo off
rem UNI.AI Community Preview: Set a new password for an account on this computer
setlocal
cd /d "%~dp0"
powershell.exe -NoProfile -ExecutionPolicy Bypass -File "%~dp0scripts\windows\uni.ps1" reset-password %*
set "UNI_EXIT=%ERRORLEVEL%"
if not defined UNI_NO_PAUSE (echo. & pause)
exit /b %UNI_EXIT%
