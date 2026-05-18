"""
WaveForge - Core Conversion Engine
Works on Windows, macOS, Linux.
FFmpeg is bundled alongside the exe.
"""

import os
import sys
import subprocess
import tempfile
import shutil
import math
import json
from dataclasses import dataclass
from pathlib import Path
from typing import Optional, Callable

import numpy as np
from PIL import Image, ImageDraw, ImageFont


# ── Locate bundled FFmpeg (works both frozen .exe and dev mode) ────────────────
def get_ffmpeg_path() -> str:
    if getattr(sys, "frozen", False):
        base = Path(sys.executable).parent
    else:
        base = Path(__file__).parent.parent

    for name in ["ffmpeg.exe", "ffmpeg"]:
        p = base / "bin" / name
        if p.exists():
            return str(p)
    # Fall back to system PATH
    return "ffmpeg"


def get_ffprobe_path() -> str:
    if getattr(sys, "frozen", False):
        base = Path(sys.executable).parent
    else:
        base = Path(__file__).parent.parent

    for name in ["ffprobe.exe", "ffprobe"]:
        p = base / "bin" / name
        if p.exists():
            return str(p)
    return "ffprobe"


# ── Config ─────────────────────────────────────────────────────────────────────
@dataclass
class ConversionConfig:
    resolution: str = "720p"
    aspect_ratio: str = "16:9"
    fps: int = 30

    bg_type: str = "gradient"
    bg_color: str = "#1a1a2e"
    bg_gradient_start: str = "#0f0c29"
    bg_gradient_end: str = "#302b63"
    image_path: Optional[str] = None

    visualizer_enabled: bool = True
    visualizer_type: str = "bars"
    visualizer_color: str = "#e94560"

    title: str = ""
    subtitle: str = ""
    text_position: str = "bottom"

    logo_path: Optional[str] = None

    def get_dimensions(self):
        base = {"720p": 720, "1080p": 1080}.get(self.resolution, 720)
        ratios = {"16:9": (16, 9), "9:16": (9, 16), "1:1": (1, 1)}
        rx, ry = ratios.get(self.aspect_ratio, (16, 9))
        if rx >= ry:
            w, h = int(base * rx / ry), base
        else:
            w, h = base, int(base * ry / rx)
        return (w + w % 2, h + h % 2)


# ── Helpers ────────────────────────────────────────────────────────────────────
def hex_to_rgb(h: str):
    h = h.lstrip("#")
    return tuple(int(h[i:i+2], 16) for i in (0, 2, 4))


def get_audio_duration(audio_path: str) -> float:
    cmd = [get_ffprobe_path(), "-v", "quiet", "-print_format", "json",
           "-show_format", audio_path]
    result = subprocess.run(cmd, capture_output=True, text=True,
                            creationflags=_no_window())
    info = json.loads(result.stdout)
    return float(info["format"]["duration"])


def get_audio_samples(audio_path: str):
    cmd = [get_ffmpeg_path(), "-i", audio_path,
           "-f", "s16le", "-acodec", "pcm_s16le",
           "-ar", "44100", "-ac", "1", "pipe:1", "-loglevel", "quiet"]
    result = subprocess.run(cmd, capture_output=True,
                            creationflags=_no_window())
    data = np.frombuffer(result.stdout, dtype=np.int16).astype(np.float32) / 32768.0
    return data, 44100


def _no_window():
    """Suppress console window on Windows when calling subprocess."""
    if sys.platform == "win32":
        return subprocess.CREATE_NO_WINDOW
    return 0


def compute_rms_frames(samples, sr, fps, n_bars=64):
    spf = sr // fps
    n_frames = len(samples) // spf
    frames = np.zeros((n_frames, n_bars), dtype=np.float32)
    for i in range(n_frames):
        chunk = samples[i * spf:(i + 1) * spf]
        if len(chunk) < spf:
            break
        fft = np.abs(np.fft.rfft(chunk * np.hanning(len(chunk))))
        log_bins = np.logspace(np.log10(1), np.log10(len(fft) - 1), n_bars + 1).astype(int)
        for b in range(n_bars):
            lo, hi = log_bins[b], log_bins[b + 1]
            if hi > lo:
                frames[i, b] = np.mean(fft[lo:hi])
    mx = frames.max()
    if mx > 0:
        frames /= mx
    for b in range(n_bars):
        frames[:, b] = np.convolve(frames[:, b], np.ones(3) / 3, mode="same")
    return frames


# ── Frame Renderer ─────────────────────────────────────────────────────────────
class FrameRenderer:
    N_BARS = 64

    def __init__(self, config: ConversionConfig):
        self.cfg = config
        self.W, self.H = config.get_dimensions()
        self._bg_cache = None
        self._logo = None
        self._fonts = self._load_fonts()
        if config.logo_path:
            try:
                self._logo = Image.open(config.logo_path).convert("RGBA")
                self._logo.thumbnail((int(self.W * 0.12), int(self.H * 0.12)))
            except Exception:
                pass

    def _load_fonts(self):
        fonts = {}
        candidates = [
            "C:/Windows/Fonts/arialbd.ttf",
            "C:/Windows/Fonts/arial.ttf",
            "C:/Windows/Fonts/segoeui.ttf",
            "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf",
            "/usr/share/fonts/truetype/liberation/LiberationSans-Bold.ttf",
        ]
        for name, size_720 in [("title", 46), ("subtitle", 26)]:
            scaled = int(size_720 * self.H / 720)
            loaded = False
            for fp in candidates:
                if os.path.exists(fp):
                    try:
                        fonts[name] = ImageFont.truetype(fp, scaled)
                        loaded = True
                        break
                    except Exception:
                        pass
            if not loaded:
                fonts[name] = ImageFont.load_default()
        return fonts

    def _make_background(self) -> Image.Image:
        if self._bg_cache is not None:
            return self._bg_cache.copy()
        img = Image.new("RGBA", (self.W, self.H))
        draw = ImageDraw.Draw(img)
        if self.cfg.bg_type == "image" and self.cfg.image_path:
            try:
                bg = Image.open(self.cfg.image_path).convert("RGBA")
                bg = bg.resize((self.W, self.H), Image.LANCZOS)
                overlay = Image.new("RGBA", (self.W, self.H), (0, 0, 0, 110))
                img = Image.alpha_composite(bg, overlay)
            except Exception:
                pass
        elif self.cfg.bg_type == "gradient":
            c1 = hex_to_rgb(self.cfg.bg_gradient_start)
            c2 = hex_to_rgb(self.cfg.bg_gradient_end)
            for y in range(self.H):
                t = y / self.H
                r = int(c1[0] + (c2[0] - c1[0]) * t)
                g = int(c1[1] + (c2[1] - c1[1]) * t)
                b = int(c1[2] + (c2[2] - c1[2]) * t)
                draw.line([(0, y), (self.W, y)], fill=(r, g, b, 255))
        else:
            draw.rectangle([(0, 0), (self.W, self.H)],
                           fill=(*hex_to_rgb(self.cfg.bg_color), 255))
        self._bg_cache = img
        return img.copy()

    def render_bars(self, img, frame_data):
        draw = ImageDraw.Draw(img, "RGBA")
        color = hex_to_rgb(self.cfg.visualizer_color)
        n = len(frame_data)
        viz_w = int(self.W * 0.84)
        viz_h = int(self.H * 0.30)
        x0 = (self.W - viz_w) // 2
        cy = self.H // 2
        bw = viz_w / (n * 1.4)
        gap = bw * 0.4
        for i, amp in enumerate(frame_data):
            bh = max(3, int(amp * viz_h))
            x = int(x0 + i * (bw + gap))
            a = int(150 + 105 * amp)
            draw.rectangle([x - 1, cy - int(bh * 1.15), x + int(bw * 1.5), cy + int(bh * 1.15)],
                           fill=(*color, 35))
            draw.rectangle([x, cy - bh, x + int(bw), cy + bh],
                           fill=(*color, a))

    def render_circular(self, img, frame_data):
        draw = ImageDraw.Draw(img, "RGBA")
        color = hex_to_rgb(self.cfg.visualizer_color)
        cx, cy = self.W // 2, self.H // 2
        base_r = int(min(self.W, self.H) * 0.18)
        n = len(frame_data)
        draw.ellipse([cx - base_r, cy - base_r, cx + base_r, cy + base_r],
                     outline=(*color, 70), width=2)
        for i, amp in enumerate(frame_data):
            angle = 2 * math.pi * i / n - math.pi / 2
            outer_r = base_r + int(amp * base_r * 1.5) + 3
            a = int(110 + 145 * amp)
            x1 = cx + int(base_r * math.cos(angle))
            y1 = cy + int(base_r * math.sin(angle))
            x2 = cx + int(outer_r * math.cos(angle))
            y2 = cy + int(outer_r * math.sin(angle))
            draw.line([(x1, y1), (x2, y2)], fill=(*color, a),
                      width=max(2, int(2.5 * self.W / 1280)))

    def render_text(self, img):
        if not self.cfg.title and not self.cfg.subtitle:
            return
        draw = ImageDraw.Draw(img, "RGBA")
        pad = int(self.H * 0.06)
        title_h = sub_h = title_w = 0
        if self.cfg.title:
            bb = draw.textbbox((0, 0), self.cfg.title, font=self.cfg and self._fonts["title"])
            title_w, title_h = bb[2] - bb[0], bb[3] - bb[1]
        if self.cfg.subtitle:
            bb = draw.textbbox((0, 0), self.cfg.subtitle, font=self._fonts["subtitle"])
            sub_h = bb[3] - bb[1]
        total_h = title_h + (sub_h + 8 if sub_h else 0)
        if self.cfg.text_position == "top":
            y = pad
        elif self.cfg.text_position == "center":
            y = (self.H - total_h) // 2
        else:
            y = self.H - total_h - pad
        if self.cfg.title:
            sx = (self.W - title_w) // 2
            draw.text((sx + 2, y + 2), self.cfg.title, font=self._fonts["title"],
                      fill=(0, 0, 0, 170))
            draw.text((sx, y), self.cfg.title, font=self._fonts["title"],
                      fill=(255, 255, 255, 235))
            y += title_h + 8
        if self.cfg.subtitle:
            bb = draw.textbbox((0, 0), self.cfg.subtitle, font=self._fonts["subtitle"])
            sw = bb[2] - bb[0]
            sx = (self.W - sw) // 2
            draw.text((sx + 1, y + 1), self.cfg.subtitle, font=self._fonts["subtitle"],
                      fill=(0, 0, 0, 150))
            draw.text((sx, y), self.cfg.subtitle, font=self._fonts["subtitle"],
                      fill=(200, 200, 200, 215))

    def render_logo(self, img):
        if not self._logo:
            return
        pad = int(self.H * 0.025)
        lw, lh = self._logo.size
        img.paste(self._logo, (self.W - lw - pad, pad), self._logo)

    def render_frame(self, frame_data) -> Image.Image:
        img = self._make_background()
        if self.cfg.visualizer_enabled and frame_data is not None:
            if self.cfg.visualizer_type == "circular":
                self.render_circular(img, frame_data)
            else:
                self.render_bars(img, frame_data)
        self.render_text(img)
        self.render_logo(img)
        return img.convert("RGB")


# ── Main Converter ─────────────────────────────────────────────────────────────
class AudioToMP4Converter:
    def __init__(self, config: ConversionConfig):
        self.cfg = config
        self.renderer = FrameRenderer(config)

    def convert(self, input_audio: str, output_mp4: str,
                progress_cb: Optional[Callable] = None,
                cancel_flag=None):

        def report(p, msg):
            if progress_cb:
                progress_cb(p, msg)

        report(2, "Reading audio info…")
        duration = get_audio_duration(input_audio)
        W, H = self.cfg.get_dimensions()
        fps = self.cfg.fps
        total_frames = int(duration * fps)

        viz_data = None
        if self.cfg.visualizer_enabled:
            report(8, "Extracting audio samples…")
            samples, sr = get_audio_samples(input_audio)
            report(15, "Computing frequency spectrum…")
            viz_data = compute_rms_frames(samples, sr, fps)

        report(20, "Rendering frames…")
        tmp_dir = tempfile.mkdtemp(prefix="waveforge_")
        frames_dir = os.path.join(tmp_dir, "frames")
        os.makedirs(frames_dir)

        try:
            for i in range(total_frames):
                if cancel_flag and cancel_flag():
                    raise RuntimeError("Cancelled by user")
                fd = viz_data[i] if (viz_data is not None and i < len(viz_data)) else None
                frame = self.renderer.render_frame(fd)
                frame.save(os.path.join(frames_dir, f"frame_{i:06d}.jpg"), "JPEG", quality=88)
                if i % 15 == 0:
                    pct = 20 + int(60 * i / total_frames)
                    report(pct, f"Rendering frame {i + 1} / {total_frames}")

            report(82, "Assembling video…")
            self._assemble(frames_dir, input_audio, output_mp4, fps, W, H, duration)
            report(100, "Done!")

        finally:
            shutil.rmtree(tmp_dir, ignore_errors=True)

    def _assemble(self, frames_dir, audio, output, fps, W, H, duration):
        pattern = os.path.join(frames_dir, "frame_%06d.jpg")
        cmd = [
            get_ffmpeg_path(), "-y",
            "-framerate", str(fps),
            "-i", pattern,
            "-i", audio,
            "-c:v", "libx264", "-preset", "fast", "-crf", "22",
            "-pix_fmt", "yuv420p",
            "-c:a", "aac", "-b:a", "192k",
            "-t", str(duration),
            "-movflags", "+faststart",
            "-vf", f"scale={W}:{H}",
            output,
            "-loglevel", "error",
        ]
        r = subprocess.run(cmd, capture_output=True, text=True,
                           creationflags=_no_window())
        if r.returncode != 0:
            raise RuntimeError(f"FFmpeg error:\n{r.stderr[:800]}")
