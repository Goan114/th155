@echo off
setlocal
cd /d "%~dp0.."
call tools\check_v140_build.cmd tools\v140_x86.cmd
if errorlevel 1 exit /b %errorlevel%
call tools\v140_x86.cmd
if errorlevel 1 exit /b %errorlevel%
cl /nologo /O2 /EHsc /MT /fp:strict /Fobuild\native\ tests\native_pad_initialization.cpp /Febuild\native\pad-initialization-test.exe /link dxguid.lib dinput8.lib user32.lib /BASE:0x10000000 /DYNAMICBASE:NO /nodefaultlib:OLDNAMES
exit /b %errorlevel%
