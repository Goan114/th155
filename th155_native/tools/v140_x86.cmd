@echo off
rem Run with CALL so the caller inherits the project-local x86 environment.
set "TH155_LAYOUT=%~dp0..\toolchains\v140\layout"
set "TH155_VC=%TH155_LAYOUT%\Program Files\Microsoft Visual Studio 14.0\VC"
set "TH155_SDK=%TH155_LAYOUT%\Windows Kits\8.1"
set "TH155_UCRT=%TH155_LAYOUT%\Windows Kits\10"
if not exist "%TH155_VC%\bin\cl.exe" (
    echo Missing project-local VS 2015 Update 3 tools. Run tools/import-local-inputs.py from the repository root. 1>&2
    exit /b 1
)
set "PATH=%TH155_VC%\bin;%TH155_SDK%\bin\x86;%PATH%"
set "INCLUDE=%TH155_VC%\include;%TH155_UCRT%\Include\10.0.10240.0\ucrt;%TH155_SDK%\Include\shared;%TH155_SDK%\Include\um;%TH155_SDK%\Include\winrt"
set "LIB=%TH155_VC%\lib;%TH155_UCRT%\Lib\10.0.10240.0\ucrt\x86;%TH155_SDK%\Lib\winv6.3\um\x86"
exit /b 0
