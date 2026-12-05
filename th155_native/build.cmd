@echo off
cd /d "%~dp0"
call tools\build_delivery.cmd %*
if errorlevel 1 pause
