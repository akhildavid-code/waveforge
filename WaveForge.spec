# WaveForge.spec
# PyInstaller build specification
# Run: pyinstaller WaveForge.spec

import os
from pathlib import Path

block_cipher = None

# Collect customtkinter data files
import customtkinter
ctk_path = Path(customtkinter.__file__).parent

a = Analysis(
    ['src/main.py'],
    pathex=['.'],
    binaries=[
        # Bundle FFmpeg binaries (download separately — see README)
        ('bin/ffmpeg.exe', 'bin'),
        ('bin/ffprobe.exe', 'bin'),
    ],
    datas=[
        # CustomTkinter themes and assets
        (str(ctk_path), 'customtkinter'),
        # App assets
        ('assets/', 'assets/'),
    ],
    hiddenimports=[
        'customtkinter',
        'PIL',
        'PIL.Image',
        'PIL.ImageDraw',
        'PIL.ImageFont',
        'numpy',
        'scipy',
        'scipy.signal',
        'scipy.fft',
        'tkinter',
        'tkinter.filedialog',
        'tkinter.colorchooser',
    ],
    hookspath=[],
    hooksconfig={},
    runtime_hooks=[],
    excludes=['matplotlib', 'moviepy', 'IPython', 'jupyter'],
    win_no_prefer_redirects=False,
    win_private_assemblies=False,
    cipher=block_cipher,
    noarchive=False,
)

pyz = PYZ(a.pure, a.zipped_data, cipher=block_cipher)

exe = EXE(
    pyz,
    a.scripts,
    [],
    exclude_binaries=True,
    name='WaveForge',
    debug=False,
    bootloader_ignore_signals=False,
    strip=False,
    upx=True,
    console=False,          # No console window
    disable_windowed_traceback=False,
    target_arch=None,
    codesign_identity=None,
    entitlements_file=None,
    icon='assets/icon.ico',  # Windows taskbar icon
    version='version_info.txt',
)

coll = COLLECT(
    exe,
    a.binaries,
    a.zipfiles,
    a.datas,
    strip=False,
    upx=True,
    upx_exclude=[],
    name='WaveForge',
)
