@echo off
setlocal
cd /d "%~dp0.."
call tools\check_v140_build.cmd tools\v140_x86.cmd
if errorlevel 1 exit /b %errorlevel%
call tools\v140_x86.cmd
if errorlevel 1 exit /b %errorlevel%
if not exist build\native\ui-rng-trace mkdir build\native\ui-rng-trace
set "TH155_TRACE_FLAGS=/nologo /c /O2 /EHsc /MT /DNDEBUG /fp:strict /DTH155_TEST_EFFECT_TRACE /FImath.h /Ireference\SQUIRREL3\include /Ireference\bullet-2.83.7\src /Ireference\bullet-dynamics-2.83.7\src /Ireference\zlib-1.2.8 /Isrc /Igenerated\shaders"
cl %TH155_TRACE_FLAGS% src\battle_runtime.cpp /Fobuild\native\ui-rng-trace\battle-runtime.obj
if errorlevel 1 exit /b %errorlevel%
cl %TH155_TRACE_FLAGS% tests\native_input_session.cpp /Fobuild\native\ui-rng-trace\input.obj
if errorlevel 1 exit /b %errorlevel%
python -X utf8 tools\link_ui_rng_trace.py
exit /b %errorlevel%
