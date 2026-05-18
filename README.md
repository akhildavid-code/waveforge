# 🎵 WaveForge — MP3 to MP4 Studio

Convert MP3 audio into polished MP4 videos with waveform visualizers, gradients, text overlays, and watermarks.

---

## 📦 Download (Windows)

> **Easiest way:** Go to [Releases](../../releases/latest) and download `WaveForge-Windows.zip`
> Extract → double-click `WaveForge.exe` — no install, no Python needed.

---

## 🚀 How to Get the .EXE (Two Methods)

### Method 1 — GitHub Actions (Automatic, Recommended)

Every push to `main` automatically builds `WaveForge.exe` on a real Windows machine.

1. Push this repo to GitHub
2. Go to **Actions** tab → **Build WaveForge Windows EXE** → click the latest run
3. Download `WaveForge-Windows.zip` from the **Artifacts** section

**To create a versioned Release:**
```bash
git tag v1.0.0
git push origin v1.0.0
```
This triggers the workflow and publishes a GitHub Release with the `.zip` attached.

---

### Method 2 — Build Locally on Windows

Requirements: Windows 10+, Python 3.11, FFmpeg

```powershell
# 1. Clone the repo
git clone https://github.com/YOUR_USERNAME/waveforge.git
cd waveforge

# 2. Install Python dependencies
pip install -r requirements.txt

# 3. Download FFmpeg and place in bin/
#    Get from: https://github.com/BtbN/FFmpeg-Builds/releases
#    Extract ffmpeg.exe and ffprobe.exe into the bin/ folder
mkdir bin
# Copy ffmpeg.exe → bin\ffmpeg.exe
# Copy ffprobe.exe → bin\ffprobe.exe

# 4. Build the EXE
pyinstaller WaveForge.spec --clean --noconfirm

# Output: dist\WaveForge\WaveForge.exe
```

---

## 🗂 Project Structure

```
waveforge/
├── src/
│   ├── main.py           # GUI application (CustomTkinter)
│   └── converter.py      # Core MP3→MP4 engine
├── assets/
│   └── icon.ico          # App icon (auto-generated if missing)
├── bin/                  # FFmpeg binaries (NOT committed to git)
│   ├── ffmpeg.exe
│   └── ffprobe.exe
├── .github/
│   └── workflows/
│       └── build.yml     # Auto-build workflow
├── WaveForge.spec        # PyInstaller config
├── version_info.txt      # Windows EXE metadata
├── requirements.txt
└── README.md
```

---

## ✨ Features

| Feature | Details |
|---------|---------|
| **Visualizer** | Waveform bars or circular — synced to audio via FFT |
| **Backgrounds** | Gradient, solid color, or custom image |
| **Text Overlay** | Title + subtitle with top/center/bottom positioning |
| **Watermark** | Logo/PNG overlay in the corner |
| **Resolution** | 720p or 1080p |
| **Aspect Ratio** | 16:9 (YouTube), 9:16 (Reels/Shorts), 1:1 (Instagram) |
| **Frame Rate** | 24, 30, or 60 fps |
| **Batch Mode** | Convert multiple MP3s at once |
| **Live Preview** | Animated canvas preview before conversion |
| **Output** | H.264 video + AAC 192kbps audio, fast-start MP4 |

---

## 🛠 Run Without Building (Dev Mode)

```bash
# Works on Windows, macOS, Linux
pip install customtkinter pillow numpy scipy

# Also need FFmpeg in bin/ or on system PATH
python src/main.py
```

---

## 🔧 Customizing the Build

Edit `WaveForge.spec` to:
- Change the app name or icon
- Add/remove bundled files
- Adjust UPX compression

Edit `version_info.txt` to update:
- App version shown in Windows Properties
- Company name, copyright

---

## 📋 System Requirements (End User)

- Windows 10 or later (64-bit)
- ~150 MB disk space
- No Python, no FFmpeg install needed (all bundled)
