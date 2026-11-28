@echo off
rem UNI.AI Community Preview: Install UNI.AI on this computer (run once, and again after an update)
setlocal
cd /d "%~dp0"
powershell.exe -NoProfile -ExecutionPolicy Bypass -File "%~dp0scripts\windows\uni.ps1" setup %*
set "UNI_EXIT=%ERRORLEVEL%"
if not defined UNI_NO_PAUSE (echo. & pause)
exit /b %UNI_EXIT%
