@echo off
setlocal
call "%~1"
if errorlevel 1 exit /b 1
if not exist build\native\v140 mkdir build\native\v140
pushd build\native\v140
cl /nologo /c /O2 /Oy- /Gy /GS- /Zl /fp:strict ..\..\..\tests\native_toolchain.cpp
if errorlevel 1 exit /b 1
link /nologo /nodefaultlib /machine:x86 /entry:start /subsystem:console /out:toolchain-test.exe native_toolchain.obj
if errorlevel 1 exit /b 1
toolchain-test.exe
if errorlevel 1 exit /b 1
python ..\..\..\tools\check_v140.py toolchain-test.exe
exit /b %errorlevel%
