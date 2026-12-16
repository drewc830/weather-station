@echo off
powershell.exe -NoProfile -ExecutionPolicy RemoteSigned -File "%~dp0Export-Weather.ps1" %*
pause
