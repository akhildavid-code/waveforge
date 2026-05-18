# WaveForge.spec
import os, sys
from pathlib import Path

block_cipher = None

import customtkinter
ctk_path = Path(customtkinter.__file__).parent

bin_dir = Path('bin')
ffmpeg  = str(bin_dir / 'ffmpeg.exe')
ffprobe = str(bin_dir / 'ffprobe.exe')

if not Path(ffmpeg).exists():
    raise FileNotFoundError(f"ffmpeg.exe not found at {ffmpeg}")
if not Path(ffprobe).exists():
    raise FileNotFoundError(f"ffprobe.exe not found at {ffprobe}")

a = Analysis(
    ['src/main.py'],
    pathex=['.', 'src'],
    binaries=[
        (ffmpeg,  'bin'),
        (ffprobe, 'bin'),
    ],
    datas=[
        (str(ctk_path), 'customtkinter'),
        ('assets/', 'assets/'),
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

pyz = PYZ(a.pure, a.zipped_data, cipher=block_cipher)

exe = EXE(
    pyz, a.scripts, [],
    exclude_binaries=True,
    name='WaveForge',
    debug=False,
    bootloader_ignore_signals=False,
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
