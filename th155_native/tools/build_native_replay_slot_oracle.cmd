@echo off
setlocal
cd /d "%~dp0.."
call tools\v140_x86.cmd
if errorlevel 1 exit /b %errorlevel%
cl /nologo /O2 /EHsc /MT /fp:strict tests\native_replay_slot_oracle.cpp /Fobuild\native\replay-slot-oracle.obj /Febuild\native\replay-slot-oracle.exe /link /BASE:0x10000000 /DYNAMICBASE:NO /NODEFAULTLIB:OLDNAMES
exit /b %errorlevel%
