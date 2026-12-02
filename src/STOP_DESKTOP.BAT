@echo off
setlocal
set "ROOT_DIR=%~dp0"
if not exist "%ROOT_DIR%scripts\prod\pocket_https.ps1" (
    for %%I in ("%~dp0..") do set "ROOT_DIR=%%~fI\"
)
powershell -NoProfile -ExecutionPolicy Bypass -File "%ROOT_DIR%scripts\prod\pocket_https.ps1" Stop
if errorlevel 1 exit /b %ERRORLEVEL%
powershell -NoProfile -ExecutionPolicy Bypass -Command ^
  "Get-CimInstance Win32_Process | Where-Object { $_.Name -like 'python*' -and $_.CommandLine -like '*run_waitress.py*' } | ForEach-Object { Stop-Process -Id $_.ProcessId -Force }"
