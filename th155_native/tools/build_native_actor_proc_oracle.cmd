@echo off
setlocal
cd /d "%~dp0.."
call tools\v140_x86.cmd
if errorlevel 1 exit /b %errorlevel%
cl /nologo /O2 /EHsc /MT /fp:strict tests\native_actor_proc_oracle.cpp /Fobuild\native\actor-proc-oracle.obj /Febuild\native\actor-proc-oracle.exe /link /BASE:0x10000000 /DYNAMICBASE:NO /NODEFAULTLIB:OLDNAMES
exit /b %errorlevel%
