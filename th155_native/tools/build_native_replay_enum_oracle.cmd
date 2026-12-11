@echo off
setlocal
cd /d "%~dp0.."
call tools\v140_x86.cmd
if errorlevel 1 exit /b %errorlevel%
set "TH155_ENUM_OBJECTS=build\native\replay-enum.rsp"
type nul > "%TH155_ENUM_OBJECTS%"
for %%S in (build\delivery\*-sq*.obj) do echo "%%S">> "%TH155_ENUM_OBJECTS%"
for %%N in (adler32 compress uncompr crc32 deflate trees zutil inflate inftrees inffast) do for %%S in (build\delivery\*-%%N.obj) do echo "%%S">> "%TH155_ENUM_OBJECTS%"
cl /nologo /O2 /EHsc /MT /fp:strict /Ireference\SQUIRREL3\include /Ireference\zlib-1.2.8 tests\native_replay_enum_oracle.cpp /Fobuild\native\replay-enum.obj /Febuild\native\replay-enum.exe @"%TH155_ENUM_OBJECTS%" /link /BASE:0x10000000 /DYNAMICBASE:NO /NODEFAULTLIB:OLDNAMES
exit /b %errorlevel%
