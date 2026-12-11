@echo off
setlocal
cd /d "%~dp0.."
call tools\check_v140_build.cmd tools\v140_x86.cmd
if errorlevel 1 exit /b %errorlevel%
call tools\v140_x86.cmd
if errorlevel 1 exit /b %errorlevel%
cl /nologo /c /O2 /EHsc /MT /fp:strict /Ireference\SQUIRREL3\include tests\native_controller_flow.cpp /Fobuild\native\controller-flow.obj
if errorlevel 1 exit /b %errorlevel%
link /nologo /out:build\native\controller-flow-test.exe @build\delivery\headless.rsp build\native\controller-flow.obj winmm.lib dxguid.lib dinput8.lib user32.lib /nodefaultlib:OLDNAMES
exit /b %errorlevel%
