@echo off
setlocal
cd /d "%~dp0.."
call tools\v140_x86.cmd
if errorlevel 1 exit /b %errorlevel%
if not exist build\native mkdir build\native
cl /nologo /O2 /EHsc /MT /fp:strict tests\native_dialog_query.cpp /Fobuild\native\dialog-query.obj /Febuild\native\dialog-query.exe /link user32.lib /NODEFAULTLIB:OLDNAMES
exit /b %errorlevel%
