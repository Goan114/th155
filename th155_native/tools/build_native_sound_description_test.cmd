@echo off
setlocal
cd /d "%~dp0.."
call tools\check_v140_build.cmd tools\v140_x86.cmd
if errorlevel 1 exit /b %errorlevel%
call tools\v140_x86.cmd
if errorlevel 1 exit /b %errorlevel%
cl /nologo /O2 /EHsc /MT /fp:strict /Fobuild\native\ src\native_music.cpp tests\native_sound_buffer_description.cpp /Febuild\native\sound-description-test.exe /link /BASE:0x10000000 /DYNAMICBASE:NO /nodefaultlib:OLDNAMES
exit /b %errorlevel%
