@echo off
rem UNI.AI Community Preview: Show whether UNI.AI is running and how it is configured
setlocal
cd /d "%~dp0"
powershell.exe -NoProfile -ExecutionPolicy Bypass -File "%~dp0scripts\windows\uni.ps1" status %*
set "UNI_EXIT=%ERRORLEVEL%"
if not defined UNI_NO_PAUSE (echo. & pause)
exit /b %UNI_EXIT%
