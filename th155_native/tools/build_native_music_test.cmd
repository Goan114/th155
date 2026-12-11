@echo off
setlocal
cd /d "%~dp0.."
call tools\check_v140_build.cmd tools\v140_x86.cmd
if errorlevel 1 exit /b 1
call tools\v140_x86.cmd
if errorlevel 1 exit /b 1
cl /nologo /O2 /EHsc /MT /fp:strict /Isrc /Fobuild\native\ src\native_audio.cpp src\native_music.cpp tests\native_music_device.cpp /Febuild\native\music-device-test.exe /link dsound.lib dxguid.lib user32.lib /nodefaultlib:OLDNAMES
exit /b %errorlevel%
