@echo off
setlocal
cd /d "%~dp0.."
call tools\check_v140_build.cmd tools\v140_x86.cmd
if errorlevel 1 exit /b %errorlevel%
call tools\v140_x86.cmd
if errorlevel 1 exit /b %errorlevel%
cl /nologo /O2 /EHsc /MT /fp:strict tests\native_text_csv_oracle.cpp /Febuild\native\text-csv-oracle.exe /Fobuild\native\text-csv-oracle.obj /link /base:0x10000000 /dynamicbase:no /nodefaultlib:OLDNAMES
if errorlevel 1 exit /b %errorlevel%
cl /nologo /O2 /EHsc /MT /fp:strict tests\native_text_csv.cpp /Febuild\native\text-csv.exe /Fobuild\native\text-csv.obj /link /nodefaultlib:OLDNAMES
exit /b %errorlevel%
