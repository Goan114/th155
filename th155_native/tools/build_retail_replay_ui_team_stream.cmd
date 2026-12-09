@echo off
setlocal
cd /d "%~dp0.."
call tools\v140_x86.cmd
if errorlevel 1 exit /b %errorlevel%
if not exist build\native mkdir build\native
cl /nologo /O2 /EHsc /MT /fp:strict /LD tests\retail_replay_ui_team_stream.cpp /Fobuild\native\retail-replay-ui-team.obj /Febuild\native\retail-replay-ui-team.dll /link /NODEFAULTLIB:OLDNAMES
if errorlevel 1 exit /b %errorlevel%
cl /nologo /O2 /EHsc /MT tests\retail_draw_capture.cpp /Fobuild\native\draw-capture-launch.obj /Febuild\native\draw-capture.exe /link advapi32.lib /NODEFAULTLIB:OLDNAMES
exit /b %errorlevel%
