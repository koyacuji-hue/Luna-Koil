@echo off
setlocal
powershell.exe -NoProfile -ExecutionPolicy RemoteSigned -File "%~dp0luna-local\start.ps1" %*
if errorlevel 1 pause
