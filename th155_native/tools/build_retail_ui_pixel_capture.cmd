@echo off
setlocal
cd /d "%~dp0.."
call tools\v140_x86.cmd
if errorlevel 1 exit /b %errorlevel%
python -X utf8 tools\build_ui_capture_shader.py
if errorlevel 1 exit /b %errorlevel%
cl /nologo /O2 /fp:strict /Oy- /EHsc /MT /DCAPTURE_DLL /DTH155_UI_PRESENT_TRACE /LD tests\retail_draw_capture.cpp /Fobuild\native\ui-pixel-capture.obj /Febuild\native\ui-pixel-capture.dll /link d3d11.lib dxgi.lib /NODEFAULTLIB:OLDNAMES
exit /b %errorlevel%
