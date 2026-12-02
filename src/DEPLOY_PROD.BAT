@echo off
setlocal EnableExtensions

for %%I in ("%~dp0..") do set "ROOT_DIR=%%~fI"
set "PROD_DIR=C:\apps\LifePIM_Prod"
set "PROD_SRC=%PROD_DIR%\src"
set "PYTHON_EXE=%PROD_DIR%\.venv\Scripts\python.exe"
set "LIFEPIM_PORT=9741"
set "LIFEPIM_HOST=127.0.0.1"
set "LIFEPIM_ENV=production"
set "LIFEPIM_ENABLE_POCKET_API=1"
set "LIFEPIM_ENABLE_PUBLIC_NOTES=0"
set "LIFEPIM_ENABLE_LOGGER_API=0"
set "PROD_LOG_DIR=%PROD_DIR%\logs"
set "PROD_START_LOG=%PROD_LOG_DIR%\run_desktop_last.log"

echo Deploying LifePIM to %PROD_DIR%

if not exist "%PROD_DIR%" mkdir "%PROD_DIR%"
if not exist "%PROD_LOG_DIR%" mkdir "%PROD_LOG_DIR%"

if not exist "%ROOT_DIR%\src\app.py" (
  echo ERROR: Source tree not found at %ROOT_DIR%
  exit /b 1
)

powershell -NoProfile -ExecutionPolicy Bypass -File "%ROOT_DIR%\scripts\prod\pocket_https.ps1" Check -ProdDir "%PROD_DIR%"
if errorlevel 1 exit /b %ERRORLEVEL%

powershell -NoProfile -ExecutionPolicy Bypass -File "%ROOT_DIR%\scripts\prod\pocket_https.ps1" Stop -ProdDir "%PROD_DIR%"
if errorlevel 1 exit /b %ERRORLEVEL%

echo Stopping any LifePIM listener on port %LIFEPIM_PORT%.
powershell -NoProfile -ExecutionPolicy Bypass -Command ^
  "$ports = Get-NetTCPConnection -LocalPort %LIFEPIM_PORT% -State Listen -ErrorAction SilentlyContinue; foreach ($p in $ports) { Stop-Process -Id $p.OwningProcess -Force -ErrorAction SilentlyContinue }; Get-CimInstance Win32_Process | Where-Object { $_.Name -like 'python*' -and $_.CommandLine -like '*run_waitress.py*' } | ForEach-Object { Stop-Process -Id $_.ProcessId -Force -ErrorAction SilentlyContinue }"
if errorlevel 1 exit /b %ERRORLEVEL%

robocopy "%ROOT_DIR%\src" "%PROD_DIR%\src" /MIR /FFT /R:2 /W:2 ^
  /XD "__pycache__" ".pytest_cache" "_codex_backup_*" ^
  /XF "*.db" "*.sqlite" "*.sqlite3" "*.duckdb" "*.db-shm" "*.db-wal" "*.sqlite-shm" "*.sqlite-wal" "*.log" "*.pyc" "*.pyo"
if errorlevel 8 exit /b %ERRORLEVEL%

robocopy "%ROOT_DIR%\scripts" "%PROD_DIR%\scripts" /MIR /FFT /R:2 /W:2 ^
  /XD "__pycache__" ".pytest_cache"
if errorlevel 8 exit /b %ERRORLEVEL%

if exist "%ROOT_DIR%\doc" (
  robocopy "%ROOT_DIR%\doc" "%PROD_DIR%\doc" /MIR /FFT /R:2 /W:2 >nul
  if errorlevel 8 exit /b %ERRORLEVEL%
)

copy /Y "%ROOT_DIR%\requirements.txt" "%PROD_DIR%\requirements.txt" >nul
if errorlevel 1 exit /b %ERRORLEVEL%

copy /Y "%ROOT_DIR%\src\RUN_DESKTOP.BAT" "%PROD_DIR%\RUN_DESKTOP.BAT" >nul
if errorlevel 1 exit /b %ERRORLEVEL%

copy /Y "%ROOT_DIR%\src\STOP_DESKTOP.BAT" "%PROD_DIR%\STOP_DESKTOP.BAT" >nul
if errorlevel 1 exit /b %ERRORLEVEL%

copy /Y "%ROOT_DIR%\lifepim-run.bat" "%PROD_DIR%\lifepim-run.bat" >nul
if errorlevel 1 exit /b %ERRORLEVEL%

if not exist "%PYTHON_EXE%" (
  echo Creating production virtual environment.
  py -3 -m venv "%PROD_DIR%\.venv"
  if errorlevel 1 exit /b %ERRORLEVEL%
)

echo Installing production requirements.
"%PYTHON_EXE%" -m pip install -r "%PROD_DIR%\requirements.txt"
if errorlevel 1 exit /b %ERRORLEVEL%

echo Compiling deployed Python files.
"%PYTHON_EXE%" -m compileall -q "%PROD_SRC%"
if errorlevel 1 exit /b %ERRORLEVEL%

echo Starting production LifePIM.
start "LifePIM Desktop" /MIN cmd /d /c call "%PROD_DIR%\RUN_DESKTOP.BAT" ^> "%PROD_START_LOG%" 2^>^&1

echo Waiting for health check.
powershell -NoProfile -ExecutionPolicy Bypass -Command ^
  "$deadline = (Get-Date).AddSeconds(20); do { try { $r = Invoke-WebRequest -UseBasicParsing -Uri 'http://127.0.0.1:%LIFEPIM_PORT%/login' -TimeoutSec 2; if ($r.StatusCode -eq 200) { Write-Host 'Local health check OK.'; exit 0 } } catch { Start-Sleep -Seconds 1 } } while ((Get-Date) -lt $deadline); Write-Host 'ERROR: Health check failed on http://127.0.0.1:%LIFEPIM_PORT%/login'; exit 1"
if errorlevel 1 (
  echo.
  echo Startup log tail from %PROD_START_LOG%:
  if exist "%PROD_START_LOG%" (
    powershell -NoProfile -ExecutionPolicy Bypass -Command "Get-Content -LiteralPath $env:PROD_START_LOG -Tail 80"
  ) else (
    echo Startup log was not created.
  )
  exit /b 1
)

powershell -NoProfile -ExecutionPolicy Bypass -File "%PROD_DIR%\scripts\prod\pocket_https.ps1" Start -ProdDir "%PROD_DIR%"
if errorlevel 1 exit /b %ERRORLEVEL%

echo Deploy complete. Desktop: http://127.0.0.1:%LIFEPIM_PORT%/notes/   Pocket: https://192.168.1.99
exit /b 0
