@echo off
setlocal
cd /d "%~dp0.."
call tools\v140_x86.cmd
if errorlevel 1 exit /b %errorlevel%
set "TH155_TABLE_OBJECTS=build\native\savedata-merge.rsp"
type nul > "%TH155_TABLE_OBJECTS%"
for %%S in (build\delivery\*-sq*.obj) do echo "%%S">> "%TH155_TABLE_OBJECTS%"
for %%N in (adler32 compress uncompr crc32 deflate trees zutil inflate inftrees inffast) do for %%S in (build\delivery\*-%%N.obj) do echo "%%S">> "%TH155_TABLE_OBJECTS%"
cl /nologo /O2 /EHsc /MT /fp:strict /Ireference\SQUIRREL3\include /Ireference\zlib-1.2.8 tests\native_savedata_merge_oracle.cpp /Fobuild\native\savedata-merge.obj /Febuild\native\savedata-merge.exe @"%TH155_TABLE_OBJECTS%" /link /BASE:0x10000000 /DYNAMICBASE:NO /NODEFAULTLIB:OLDNAMES
exit /b %errorlevel%
