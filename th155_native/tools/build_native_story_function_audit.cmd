@echo off
setlocal
cd /d "%~dp0.."
call tools\build_native_text_csv_oracle.cmd
if errorlevel 1 exit /b %errorlevel%
call tools\v140_x86.cmd
if errorlevel 1 exit /b %errorlevel%
cl /nologo /c /O2 /EHsc /MT /fp:strict /Ireference\SQUIRREL3\include tests\native_story_function_compile.cpp /Fobuild\native\story-function-compile.obj
if errorlevel 1 exit /b %errorlevel%
link /nologo /out:build\native\story-function-compile.exe @build\delivery\headless.rsp build\native\story-function-compile.obj winmm.lib /nodefaultlib:OLDNAMES
exit /b %errorlevel%
