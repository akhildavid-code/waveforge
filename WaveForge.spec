# WaveForge.spec
import os, sys
from pathlib import Path

block_cipher = None

import customtkinter
ctk_path = Path(customtkinter.__file__).parent

ffmpeg  = os.path.join('bin', 'ffmpeg.exe')
ffprobe = os.path.join('bin', 'ffprobe.exe')

if not os.path.exists(ffmpeg):
    raise FileNotFoundError("bin/ffmpeg.exe not found — run FFmpeg download step first")
if not os.path.exists(ffprobe):
    raise FileNotFoundError("bin/ffprobe.exe not found — run FFmpeg download step first")

a = Analysis(
    ['src/main.py'],
    pathex=['.', 'src'],
    binaries=[
        (ffmpeg,  'bin'),
        (ffprobe, 'bin'),
    ],
    datas=[
        (str(ctk_path), 'customtkinter'),
        ('assets', 'assets'),
    ],
    hiddenimports=[
        'customtkinter',
        'PIL', 'PIL.Image', 'PIL.ImageDraw', 'PIL.ImageFont', 'PIL.ImageTk',
        'numpy', 'numpy.core', 'numpy.fft',
        'scipy', 'scipy.signal', 'scipy.fft',
        'tkinter', 'tkinter.filedialog', 'tkinter.colorchooser',
        'json', 'math', 'threading', 'pathlib', 'subprocess',
        'tempfile', 'shutil',
    ],
    hookspath=[],
    runtime_hooks=[],
    excludes=['matplotlib', 'moviepy', 'IPython', 'jupyter', 'pandas'],
    cipher=block_cipher,
    noarchive=False,
)

# Verify ffmpeg ends up in bin/ inside the bundle
print(f"[spec] Bundling: {ffmpeg} -> bin/")
print(f"[spec] Bundling: {ffprobe} -> bin/")

pyz = PYZ(a.pure, a.zipped_data, cipher=block_cipher)

exe = EXE(
    pyz, a.scripts, [],
    exclude_binaries=True,
    name='WaveForge',
    debug=False,
    strip=False,
    upx=True,
    console=False,
    icon='assets/icon.ico',
    version='version_info.txt',
)

coll = COLLECT(
    exe, a.binaries, a.zipfiles, a.datas,
    strip=False, upx=True, upx_exclude=[],
    name='WaveForge',
)
