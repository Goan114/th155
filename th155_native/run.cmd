@echo off
cd /d "%~dp0"
if not exist runtime\assets\manifest.json (
 echo Run configure-resources.cmd with the prepared resource directory first.
 pause
 exit /b 1
)
if not exist bin\th155-native.exe (
 echo Run build.cmd first.
 pause
 exit /b 1
)
bin\th155-native.exe runtime\assets %*
if errorlevel 1 pause
