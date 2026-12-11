@echo off
setlocal
cd /d "%~dp0.."
call tools\v140_x86.cmd
if errorlevel 1 exit /b %errorlevel%
cl /nologo /O2 /EHsc /MT /fp:strict tests\native_player_input_oracle.cpp /Fobuild\native\player-input-oracle.obj /Febuild\native\player-input-oracle.exe /link /BASE:0x10000000 /DYNAMICBASE:NO /NODEFAULTLIB:OLDNAMES
exit /b %errorlevel%
