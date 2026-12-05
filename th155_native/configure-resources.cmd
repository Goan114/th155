@echo off
cd /d "%~dp0"
python -X utf8 tools\configure_delivery_resources.py %*
if errorlevel 1 pause
