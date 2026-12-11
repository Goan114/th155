"""Compile only the diagnostic UV word shader with the installed FXC."""
import os,shutil,subprocess
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1]
fxc=shutil.which('fxc')
if not fxc:
 installed=sorted((Path(os.environ['ProgramFiles(x86)'])/'Windows Kits/10/bin').glob('*/x86/fxc.exe'));assert installed;fxc=installed[-1]
subprocess.run([str(fxc),'/nologo','/O3','/Gis','/T','ps_4_0','/E','EncodeUVPS','/Vn','NativeUiCaptureUVPS','/Fh','build/native/ui-capture-uv-ps.h','tests/native_ui_vertex_probe.hlsl'],cwd=ROOT,check=True)
