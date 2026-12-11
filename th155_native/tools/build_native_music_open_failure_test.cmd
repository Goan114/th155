@echo off
setlocal
cd /d "%~dp0.."
call tools\check_v140_build.cmd tools\v140_x86.cmd
if errorlevel 1 exit /b %errorlevel%
call tools\v140_x86.cmd
if errorlevel 1 exit /b %errorlevel%
cl /nologo /c /O2 /EHsc /MT /fp:strict /Ireference\SQUIRREL3\include tests\native_music_open_failure.cpp /Fobuild\native\music-open-failure.obj
if errorlevel 1 exit /b %errorlevel%
link /nologo /out:build\native\music-open-failure-test.exe @build\delivery\headless.rsp build\native\music-open-failure.obj winmm.lib /BASE:0x10000000 /DYNAMICBASE:NO /nodefaultlib:OLDNAMES
exit /b %errorlevel%
