@echo off
setlocal
cd /d "%~dp0.."
call tools\v140_x86.cmd
if errorlevel 1 exit /b %errorlevel%
if not exist build\native mkdir build\native
cl /nologo /O2 /EHsc /MT /fp:strict /Ireference\bullet-2.83.7\src tests\native_actor_contacts_oracle.cpp /Febuild\native\actor-contact-types.exe /Fobuild\native\actor-contact-types.obj /link /base:0x10000000 /dynamicbase:no /nodefaultlib:OLDNAMES
exit /b %errorlevel%
