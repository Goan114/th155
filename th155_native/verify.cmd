@echo off
cd /d "%~dp0"
python -X utf8 tools\verify_delivery.py
if errorlevel 1 pause
