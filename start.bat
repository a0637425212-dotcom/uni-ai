@echo off
rem UNI.AI Community Preview: Start UNI.AI (API and dashboard) in the background
setlocal
cd /d "%~dp0"
powershell.exe -NoProfile -ExecutionPolicy Bypass -File "%~dp0scripts\windows\uni.ps1" start %*
set "UNI_EXIT=%ERRORLEVEL%"
if not defined UNI_NO_PAUSE (echo. & pause)
exit /b %UNI_EXIT%
