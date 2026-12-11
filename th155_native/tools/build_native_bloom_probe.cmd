@echo off
setlocal
cd /d "%~dp0.."
call tools\v140_x86.cmd
if errorlevel 1 exit /b %errorlevel%
cl /nologo /O2 /fp:strict /EHsc /MT tests\native_bloom_pixels.cpp /Fobuild\native\bloom-pixels.obj /Febuild\native\bloom-pixels.exe /link d3d11.lib dxgi.lib /nodefaultlib:OLDNAMES
exit /b %errorlevel%
