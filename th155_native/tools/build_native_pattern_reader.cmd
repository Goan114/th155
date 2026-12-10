@echo off
setlocal
cd /d "%~dp0.."
call tools\v140_x86.cmd
if errorlevel 1 exit /b %errorlevel%
if not exist build\native mkdir build\native
cl /nologo /O2 /EHsc /MT /DNDEBUG /fp:strict tests\native_actor_pattern.cpp /Fobuild\native\actor-pattern-test.obj /Febuild\native\actor-pattern-test.exe /link /nodefaultlib:OLDNAMES
exit /b %errorlevel%
