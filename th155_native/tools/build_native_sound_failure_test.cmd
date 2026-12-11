@echo off
setlocal
cd /d "%~dp0.."
call tools\v140_x86.cmd
if errorlevel 1 exit /b %errorlevel%
cl /nologo /c /O2 /EHsc /MT /fp:strict /Ireference\SQUIRREL3\include tests\native_sound_failure.cpp /Fobuild\native\sound-failure-test.obj
if errorlevel 1 exit /b %errorlevel%
link /nologo /out:build\native\sound-failure-test.exe @build\delivery\headless.rsp build\native\sound-failure-test.obj winmm.lib /BASE:0x10000000 /DYNAMICBASE:NO /nodefaultlib:OLDNAMES
exit /b %errorlevel%
