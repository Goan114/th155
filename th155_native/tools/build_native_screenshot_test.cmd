@echo off
setlocal
cd /d "%~dp0.."
call tools\v140_x86.cmd
if errorlevel 1 exit /b %errorlevel%
cl /nologo /O2 /EHsc /MT /fp:strict tests\native_screenshot.cpp /Fobuild\native\screenshot-test.obj /Febuild\native\screenshot-test.exe /link /NODEFAULTLIB:OLDNAMES
exit /b %errorlevel%
