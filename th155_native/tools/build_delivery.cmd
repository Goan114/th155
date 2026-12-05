@echo off
setlocal
cd /d "%~dp0.."
call tools\v140_x86.cmd
if errorlevel 1 exit /b 1
python -X utf8 tools\build_delivery.py %*
exit /b %errorlevel%
