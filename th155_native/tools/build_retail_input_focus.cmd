@echo off
setlocal
cd /d "%~dp0.."
call tools\check_v140_build.cmd tools\v140_x86.cmd
if errorlevel 1 exit /b %errorlevel%
call tools\v140_x86.cmd
if errorlevel 1 exit /b %errorlevel%
cl /nologo /O2 /EHsc /MT /fp:strict /LD tests\retail_input_focus.cpp /Fobuild\native\retail-input-focus.obj /Febuild\native\retail-input-focus.dll /link user32.lib /NODEFAULTLIB:OLDNAMES
exit /b %errorlevel%
