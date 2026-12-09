@echo off
setlocal
set "cleanup_script=%~dp0th155_native\tools\cleanup-replay-case-resources.ps1"
if not exist "%cleanup_script%" (
  echo Cleanup script not found: "%cleanup_script%"
  pause
  exit /b 1
)
echo Previewing verified redundant replay resource directories...
echo Shared resources, saves, replay corpus and minimal evidence are retained.
echo.
powershell.exe -NoLogo -NoProfile -File "%cleanup_script%"
if errorlevel 1 goto failed
if /I "%~1"=="--preview" exit /b 0
echo.
choice /C YN /N /M "Delete ONLY the verified directories listed above? [Y/N] "
if errorlevel 2 goto cancelled
if errorlevel 1 goto cleanup
goto cancelled
:cleanup
powershell.exe -NoLogo -NoProfile -File "%cleanup_script%" -Delete
if errorlevel 1 goto failed
echo.
echo Cleanup completed.
pause
exit /b 0
:cancelled
echo Cancelled. Nothing deleted.
pause
exit /b 0
:failed
echo.
echo Cleanup failed. Read the error above before retrying.
pause
exit /b 1
