@echo off
setlocal
powershell.exe -NoProfile -ExecutionPolicy RemoteSigned -File "%~dp0developer\start.ps1" %*
set "LUNA_RC=%ERRORLEVEL%"
if not "%LUNA_RC%"=="0" echo Luna exited with an error. Check the console above.
exit /b %LUNA_RC%