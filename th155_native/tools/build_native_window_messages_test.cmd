@echo off
setlocal
cd /d "%~dp0.."
call tools\v140_x86.cmd
if errorlevel 1 exit /b %errorlevel%
cl /nologo /O2 /EHsc /MT /fp:strict tests\native_window_messages.cpp /Fobuild\native\window-messages-test.obj /Febuild\native\window-messages-test.exe /link /BASE:0x10000000 /DYNAMICBASE:NO /NODEFAULTLIB:OLDNAMES
if errorlevel 1 exit /b %errorlevel%
if not exist build\delivery\objects.rsp exit /b 1
cl /nologo /c /O2 /EHsc /MT /fp:strict tests\native_window_device.cpp /Fobuild\native\window-device-test.obj
if errorlevel 1 exit /b %errorlevel%
link /nologo /out:build\native\window-device-test.exe @build\delivery\objects.rsp build\native\window-device-test.obj d3d11.lib dxgi.lib user32.lib dsound.lib dinput8.lib dxguid.lib winmm.lib /nodefaultlib:OLDNAMES
exit /b %errorlevel%
