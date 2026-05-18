"""
WaveForge - Windows Desktop Application
Beautiful dark-themed GUI built with CustomTkinter
"""

import os
import sys
import json
import math
import threading
import tkinter as tk
from tkinter import filedialog, colorchooser
from pathlib import Path
import customtkinter as ctk
from PIL import Image, ImageTk, ImageDraw
import numpy as np

# Add src to path when running as script
if not getattr(sys, "frozen", False):
    sys.path.insert(0, str(Path(__file__).parent))

from converter import AudioToMP4Converter, ConversionConfig

# ── Theme ──────────────────────────────────────────────────────────────────────
ctk.set_appearance_mode("dark")
ctk.set_default_color_theme("dark-blue")

ACCENT   = "#e94560"
ACCENT2  = "#7c6cf8"
ACCENT3  = "#00d4aa"
BG       = "#090b10"
SURFACE  = "#0f1117"
SURFACE2 = "#161923"
BORDER   = "#1e2535"
TEXT     = "#e8ecf4"
MUTED    = "#5a6380"

FONT_H1    = ("Segoe UI", 22, "bold")
FONT_H2    = ("Segoe UI", 14, "bold")
FONT_BODY  = ("Segoe UI", 12)
FONT_SMALL = ("Segoe UI", 10)
FONT_MONO  = ("Consolas", 10)


# ── Reusable widgets ───────────────────────────────────────────────────────────
class SectionLabel(ctk.CTkLabel):
    def __init__(self, parent, text, **kw):
        super().__init__(parent, text=text.upper(),
                         font=("Consolas", 10, "bold"),
                         text_color=MUTED, **kw)


class ColorButton(ctk.CTkButton):
    """A button that opens a color picker and shows the chosen color."""
    def __init__(self, parent, initial="#1a1a2e", on_change=None, **kw):
        self._color = initial
        self._on_change = on_change
        super().__init__(parent,
                         text=initial,
                         fg_color=initial,
                         hover_color=initial,
                         text_color=self._contrast(initial),
                         font=FONT_MONO,
                         width=130, height=32,
                         corner_radius=6,
                         command=self._pick,
                         **kw)

    def _pick(self):
        result = colorchooser.askcolor(color=self._color, title="Pick Color")
        if result and result[1]:
            self.set_color(result[1])
            if self._on_change:
                self._on_change(result[1])

    def set_color(self, hex_color):
        self._color = hex_color
        self.configure(fg_color=hex_color, hover_color=hex_color,
                       text=hex_color,
                       text_color=self._contrast(hex_color))

    def get(self):
        return self._color

    @staticmethod
    def _contrast(hex_color):
        r, g, b = int(hex_color[1:3], 16), int(hex_color[3:5], 16), int(hex_color[5:7], 16)
        return "#000000" if (r * 299 + g * 587 + b * 114) / 1000 > 128 else "#ffffff"


class SegmentedRow(ctk.CTkFrame):
    """Custom segmented button group."""
    def __init__(self, parent, options, default=None, on_change=None, **kw):
        super().__init__(parent, fg_color="transparent", **kw)
        self._on_change = on_change
        self._buttons = {}
        self._selected = default or options[0]
        for i, opt in enumerate(options):
            b = ctk.CTkButton(
                self, text=opt, font=FONT_SMALL,
                width=0, height=30, corner_radius=6,
                fg_color=SURFACE2, hover_color="#2a3040",
                border_width=1, border_color=BORDER,
                text_color=MUTED,
                command=lambda o=opt: self._select(o)
            )
            b.grid(row=0, column=i, padx=(0, 4))
            self._buttons[opt] = b
        self._highlight(self._selected)

    def _select(self, opt):
        self._selected = opt
        self._highlight(opt)
        if self._on_change:
            self._on_change(opt)

    def _highlight(self, opt):
        for k, b in self._buttons.items():
            if k == opt:
                b.configure(fg_color="#1e1535", border_color=ACCENT2, text_color=ACCENT2)
            else:
                b.configure(fg_color=SURFACE2, border_color=BORDER, text_color=MUTED)

    def get(self):
        return self._selected

    def set(self, val):
        self._select(val)


class DropZone(ctk.CTkFrame):
    """Drag-and-drop style file picker."""
    def __init__(self, parent, label, filetypes, icon="📁",
                 accent=ACCENT2, on_file=None, **kw):
        super().__init__(parent, fg_color=SURFACE2,
                         border_width=2, border_color=BORDER,
                         corner_radius=10, **kw)
        self._on_file = on_file
        self._filetypes = filetypes
        self._accent = accent
        self._path = None

        self.grid_columnconfigure(0, weight=1)
        ctk.CTkLabel(self, text=icon, font=("Segoe UI Emoji", 26)).grid(row=0, pady=(14, 4))
        self._main_lbl = ctk.CTkLabel(self, text=label, font=FONT_BODY, text_color=TEXT)
        self._main_lbl.grid(row=1)
        self._sub_lbl = ctk.CTkLabel(self, text="Click to browse", font=FONT_SMALL, text_color=MUTED)
        self._sub_lbl.grid(row=2, pady=(2, 14))

        self.bind("<Button-1>", lambda e: self._browse())
        for child in self.winfo_children():
            child.bind("<Button-1>", lambda e: self._browse())

    def _browse(self):
        path = filedialog.askopenfilename(filetypes=self._filetypes)
        if path:
            self.set_file(path)

    def set_file(self, path):
        self._path = path
        name = Path(path).name
        short = name if len(name) <= 28 else name[:25] + "…"
        self._main_lbl.configure(text=short, text_color=ACCENT3)
        self._sub_lbl.configure(text="✓ File selected", text_color=ACCENT3)
        self.configure(border_color=ACCENT3)
        if self._on_file:
            self._on_file(path)

    def clear(self):
        self._path = None
        self._main_lbl.configure(text="No file selected", text_color=TEXT)
        self._sub_lbl.configure(text="Click to browse", text_color=MUTED)
        self.configure(border_color=BORDER)

    def get(self):
        return self._path


# ── Preview Canvas ─────────────────────────────────────────────────────────────
class PreviewCanvas(ctk.CTkFrame):
    def __init__(self, parent, width=320, height=180, **kw):
        super().__init__(parent, width=width, height=height,
                         fg_color="#000000", corner_radius=8, **kw)
        self._cw = width
        self._ch = height
        self._phase = 0.0
        self._anim_id = None
        self._cfg = None

        self._canvas = tk.Canvas(self, width=width, height=height,
                                 bg=BG, highlightthickness=0,
                                 bd=0)
        self._canvas.pack(fill="both", expand=True)

    def update_config(self, cfg):
        self._cfg = cfg
        if self._anim_id:
            self._canvas.after_cancel(self._anim_id)
            self._anim_id = None
        self._render()

    def _render(self):
        if not self._cfg:
            return
        cfg = self._cfg
        c = self._canvas
        W, H = self._cw, self._ch

        c.delete("all")

        # Background
        if cfg.bg_type == "image" and cfg.image_path and os.path.exists(cfg.image_path):
            try:
                from PIL import Image as PILImage, ImageTk
                bg = PILImage.open(cfg.image_path).convert("RGB")
                bg = bg.resize((W, H))
                # Darken overlay
                overlay = PILImage.new("RGB", (W, H), (0, 0, 0))
                bg = PILImage.blend(bg, overlay, 0.4)
                self._bg_photo = ImageTk.PhotoImage(bg)
                c.create_image(0, 0, anchor="nw", image=self._bg_photo)
            except Exception:
                c.create_rectangle(0, 0, W, H, fill="#1a1a2e", outline="")
        elif cfg.bg_type == "gradient":
            c1 = self._hex(cfg.bg_gradient_start)
            c2 = self._hex(cfg.bg_gradient_end)
            for y in range(H):
                t = y / H
                r = int(c1[0] + (c2[0] - c1[0]) * t)
                g = int(c1[1] + (c2[1] - c1[1]) * t)
                b = int(c1[2] + (c2[2] - c1[2]) * t)
                c.create_line(0, y, W, y, fill=f"#{r:02x}{g:02x}{b:02x}")
        else:
            c.create_rectangle(0, 0, W, H, fill=cfg.bg_color, outline="")

        # Visualizer
        if cfg.visualizer_enabled:
            self._phase += 0.05
            vc = cfg.visualizer_color
            N = 40
            if cfg.visualizer_type == "bars":
                vw = W * 0.82
                x0 = (W - vw) / 2
                bw = vw / (N * 1.4)
                gap = bw * 0.4
                cy = H / 2
                for i in range(N):
                    amp = 0.25 + 0.55 * abs(math.sin(self._phase + i * 0.25 + math.sin(i * 0.1) * 2))
                    bh = max(2, amp * H * 0.30)
                    x = x0 + i * (bw + gap)
                    c.create_rectangle(x, cy - bh, x + bw, cy + bh, fill=vc, outline="")
            else:
                cx2, cy2 = W / 2, H / 2
                base = min(W, H) * 0.18
                c.create_oval(cx2 - base, cy2 - base, cx2 + base, cy2 + base,
                              outline=vc, width=1)
                for i in range(N):
                    ang = 2 * math.pi * i / N - math.pi / 2
                    amp = 0.2 + 0.6 * abs(math.sin(self._phase + i * 0.18 + math.sin(i * 0.08) * 2))
                    outer = base + amp * base * 1.4 + 2
                    x1 = cx2 + base * math.cos(ang)
                    y1 = cy2 + base * math.sin(ang)
                    x2 = cx2 + outer * math.cos(ang)
                    y2 = cy2 + outer * math.sin(ang)
                    c.create_line(x1, y1, x2, y2, fill=vc, width=2)

        # Text overlay
        if cfg.title or cfg.subtitle:
            pad = H * 0.07
            font_t = ("Segoe UI", max(8, int(14 * H / 180)), "bold")
            font_s = ("Segoe UI", max(7, int(9 * H / 180)))
            th = int(14 * H / 180) + (int(9 * H / 180) + 4 if cfg.subtitle else 0)
            if cfg.text_position == "top":
                y = pad
            elif cfg.text_position == "center":
                y = (H - th) / 2
            else:
                y = H - th - pad
            if cfg.title:
                c.create_text(W / 2 + 1, y + 1, text=cfg.title,
                              font=font_t, fill="#000000", anchor="n")
                c.create_text(W / 2, y, text=cfg.title,
                              font=font_t, fill="white", anchor="n")
                y += int(14 * H / 180) + 6
            if cfg.subtitle:
                c.create_text(W / 2, y, text=cfg.subtitle,
                              font=font_s, fill="#aaaaaa", anchor="n")

        # Border
        c.create_rectangle(0, 0, W - 1, H - 1, outline=BORDER, width=1)

        if cfg.visualizer_enabled:
            self._anim_id = c.after(33, self._render)

    @staticmethod
    def _hex(h):
        h = h.lstrip("#")
        return int(h[0:2], 16), int(h[2:4], 16), int(h[4:6], 16)


# ── Main App Window ────────────────────────────────────────────────────────────
class WaveForgeApp(ctk.CTk):
    def __init__(self):
        super().__init__()
        self.title("WaveForge  —  Audio to MP4 Studio")
        self.geometry("1060x780")
        self.minsize(900, 680)
        self.configure(fg_color=BG)

        self._cancel_flag = False
        self._job_thread = None

        self._build_ui()
        self._refresh_preview()

    # ── UI Construction ────────────────────────────────────────────────────────
    def _build_ui(self):
        self.grid_columnconfigure(0, weight=1)
        self.grid_columnconfigure(1, weight=0)
        self.grid_rowconfigure(1, weight=1)

        self._build_header()
        self._build_left_panel()
        self._build_right_panel()

    def _build_header(self):
        hdr = ctk.CTkFrame(self, fg_color=SURFACE, corner_radius=0, height=56)
        hdr.grid(row=0, column=0, columnspan=2, sticky="ew")
        hdr.grid_propagate(False)
        hdr.grid_columnconfigure(1, weight=1)

        # Logo
        logo_frame = ctk.CTkFrame(hdr, fg_color="transparent")
        logo_frame.grid(row=0, column=0, padx=20, pady=12, sticky="w")
        ctk.CTkLabel(logo_frame, text="🎵", font=("Segoe UI Emoji", 20)).pack(side="left", padx=(0, 8))
        ctk.CTkLabel(logo_frame, text="Wave", font=("Segoe UI", 18, "bold"),
                     text_color=TEXT).pack(side="left")
        ctk.CTkLabel(logo_frame, text="Forge", font=("Segoe UI", 18, "bold"),
                     text_color=ACCENT).pack(side="left")

        ctk.CTkLabel(hdr, text="MP3 / WAV → MP4 STUDIO",
                     font=FONT_MONO, text_color=MUTED).grid(row=0, column=2, padx=20)

    def _build_left_panel(self):
        left = ctk.CTkScrollableFrame(self, fg_color=BG, corner_radius=0)
        left.grid(row=1, column=0, sticky="nsew", padx=(16, 8), pady=16)
        left.grid_columnconfigure(0, weight=1)

        row = 0

        # ── Input Files ──
        row = self._section(left, "Input Files", row)

        file_row = ctk.CTkFrame(left, fg_color="transparent")
        file_row.grid(row=row, column=0, sticky="ew", pady=(0, 12))
        file_row.grid_columnconfigure(0, weight=1)
        file_row.grid_columnconfigure(1, weight=1)
        row += 1

        self._audio_drop = DropZone(file_row, "Drop MP3 or WAV File",
                                    [("Audio Files", "*.mp3 *.wav"),
                                     ("MP3 Audio", "*.mp3"),
                                     ("WAV Audio", "*.wav")],
                                    icon="🎧", accent=ACCENT,
                                    on_file=self._on_audio_selected)
        self._audio_drop.grid(row=0, column=0, padx=(0, 6), sticky="ew")

        self._image_drop = DropZone(file_row, "Background Image",
                                    [("Images", "*.jpg *.jpeg *.png *.webp *.bmp")],
                                    icon="🖼", accent=ACCENT2,
                                    on_file=self._on_image_selected)
        self._image_drop.grid(row=0, column=1, sticky="ew")

        self._logo_drop = DropZone(left, "Watermark / Logo (optional)",
                                   [("Images", "*.jpg *.jpeg *.png")],
                                   icon="💧", accent=ACCENT3,
                                   on_file=lambda p: self._refresh_preview())
        self._logo_drop.grid(row=row, column=0, sticky="ew", pady=(0, 16))
        row += 1

        # ── Video Settings ──
        row = self._section(left, "Video Settings", row)

        sg = ctk.CTkFrame(left, fg_color="transparent")
        sg.grid(row=row, column=0, sticky="ew", pady=(0, 12))
        sg.grid_columnconfigure((0, 1, 2), weight=1)
        row += 1

        self._lbl_field(sg, "Resolution", 0, 0)
        self._res = SegmentedRow(sg, ["720p", "1080p"], default="720p",
                                 on_change=lambda v: self._refresh_preview())
        self._res.grid(row=1, column=0, padx=4, sticky="w")

        self._lbl_field(sg, "Aspect Ratio", 0, 1)
        self._ar = SegmentedRow(sg, ["16:9", "9:16", "1:1"], default="16:9",
                                on_change=lambda v: self._refresh_preview())
        self._ar.grid(row=1, column=1, padx=4, sticky="w")

        self._lbl_field(sg, "Frame Rate", 0, 2)
        self._fps = SegmentedRow(sg, ["24fps", "30fps", "60fps"], default="30fps",
                                 on_change=lambda v: self._refresh_preview())
        self._fps.grid(row=1, column=2, padx=4, sticky="w")

        # ── Background ──
        row = self._section(left, "Background", row)

        bg_top = ctk.CTkFrame(left, fg_color="transparent")
        bg_top.grid(row=row, column=0, sticky="ew", pady=(0, 8))
        row += 1

        self._lbl_field(bg_top, "Type", 0, 0)
        self._bg_type = SegmentedRow(bg_top, ["Gradient", "Solid Color", "Image"],
                                     default="Gradient",
                                     on_change=self._on_bg_type_change)
        self._bg_type.grid(row=1, column=0, sticky="w")

        self._bg_colors_frame = ctk.CTkFrame(left, fg_color="transparent")
        self._bg_colors_frame.grid(row=row, column=0, sticky="ew", pady=(0, 12))
        row += 1

        self._lbl_field(self._bg_colors_frame, "Gradient Start", 0, 0)
        self._grad_start = ColorButton(self._bg_colors_frame, "#0f0c29",
                                       on_change=lambda c: self._refresh_preview())
        self._grad_start.grid(row=1, column=0, padx=(0, 12), sticky="w")

        self._lbl_field(self._bg_colors_frame, "Gradient End", 0, 1)
        self._grad_end = ColorButton(self._bg_colors_frame, "#302b63",
                                     on_change=lambda c: self._refresh_preview())
        self._grad_end.grid(row=1, column=1, padx=(0, 12), sticky="w")

        self._solid_frame = ctk.CTkFrame(left, fg_color="transparent")
        self._solid_color = ColorButton(self._solid_frame, "#1a1a2e",
                                        on_change=lambda c: self._refresh_preview())
        self._lbl_field(self._solid_frame, "Background Color", 0, 0)
        self._solid_color.grid(row=1, column=0, sticky="w")

        # ── Visualizer ──
        row = self._section(left, "Audio Visualizer", row)

        viz_row = ctk.CTkFrame(left, fg_color="transparent")
        viz_row.grid(row=row, column=0, sticky="ew", pady=(0, 12))
        viz_row.grid_columnconfigure((0, 1, 2), weight=0)
        row += 1

        self._viz_enabled = ctk.BooleanVar(value=True)
        ctk.CTkSwitch(viz_row, text="Enable Visualizer",
                      variable=self._viz_enabled,
                      font=FONT_BODY, text_color=TEXT,
                      progress_color=ACCENT,
                      command=self._refresh_preview).grid(row=0, column=0, padx=(0, 24), sticky="w")

        self._lbl_field(viz_row, "Type", 0, 1)
        self._viz_type = SegmentedRow(viz_row, ["Bars", "Circular"],
                                      default="Bars",
                                      on_change=lambda v: self._refresh_preview())
        self._viz_type.grid(row=1, column=1, padx=(0, 24), sticky="w")

        self._lbl_field(viz_row, "Color", 0, 2)
        self._viz_color = ColorButton(viz_row, "#e94560",
                                      on_change=lambda c: self._refresh_preview())
        self._viz_color.grid(row=1, column=2, sticky="w")

        # ── Text Overlay ──
        row = self._section(left, "Text Overlay", row)

        txt_frame = ctk.CTkFrame(left, fg_color="transparent")
        txt_frame.grid(row=row, column=0, sticky="ew", pady=(0, 12))
        txt_frame.grid_columnconfigure((0, 1), weight=1)
        row += 1

        self._lbl_field(txt_frame, "Title", 0, 0)
        self._title_var = ctk.StringVar()
        self._title_var.trace_add("write", lambda *_: self._refresh_preview())
        ctk.CTkEntry(txt_frame, textvariable=self._title_var,
                     placeholder_text="Episode name, track title…",
                     font=FONT_BODY, fg_color=SURFACE2,
                     border_color=BORDER, height=34
                     ).grid(row=1, column=0, padx=(0, 8), sticky="ew")

        self._lbl_field(txt_frame, "Subtitle", 0, 1)
        self._subtitle_var = ctk.StringVar()
        self._subtitle_var.trace_add("write", lambda *_: self._refresh_preview())
        ctk.CTkEntry(txt_frame, textvariable=self._subtitle_var,
                     placeholder_text="Artist, description…",
                     font=FONT_BODY, fg_color=SURFACE2,
                     border_color=BORDER, height=34
                     ).grid(row=1, column=1, sticky="ew")

        self._lbl_field(txt_frame, "Position", 2, 0)
        self._text_pos = SegmentedRow(txt_frame, ["Top", "Center", "Bottom"],
                                      default="Bottom",
                                      on_change=lambda v: self._refresh_preview())
        self._text_pos.grid(row=3, column=0, columnspan=2, sticky="w", pady=(4, 0))

        # ── Batch Mode ──
        row = self._section(left, "Batch Conversion", row)

        batch_frame = ctk.CTkFrame(left, fg_color=SURFACE2,
                                   corner_radius=10, border_width=1,
                                   border_color=BORDER)
        batch_frame.grid(row=row, column=0, sticky="ew", pady=(0, 20))
        batch_frame.grid_columnconfigure(0, weight=1)
        row += 1

        ctk.CTkLabel(batch_frame,
                     text="Convert multiple MP3 or WAV files at once using current settings.",
                     font=FONT_SMALL, text_color=MUTED, wraplength=480
                     ).grid(row=0, padx=16, pady=(12, 8), sticky="w")

        btn_row = ctk.CTkFrame(batch_frame, fg_color="transparent")
        btn_row.grid(row=1, padx=12, pady=(0, 12), sticky="w")

        ctk.CTkButton(btn_row, text="Select Audio Files",
                      font=FONT_BODY, width=160, height=34,
                      fg_color=SURFACE, border_width=1, border_color=BORDER,
                      hover_color="#1e2535", text_color=TEXT,
                      command=self._batch_select).pack(side="left", padx=(0, 8))

        ctk.CTkButton(btn_row, text="Select Output Folder",
                      font=FONT_BODY, width=160, height=34,
                      fg_color=SURFACE, border_width=1, border_color=BORDER,
                      hover_color="#1e2535", text_color=TEXT,
                      command=self._batch_output_select).pack(side="left")

        self._batch_lbl = ctk.CTkLabel(batch_frame, text="No files selected",
                                       font=FONT_MONO, text_color=MUTED)
        self._batch_lbl.grid(row=2, padx=16, pady=(0, 8), sticky="w")

        self._batch_btn = ctk.CTkButton(batch_frame, text="▶  Batch Convert",
                                        font=FONT_BODY, height=36,
                                        fg_color=ACCENT3, hover_color="#00a882",
                                        text_color="#000000",
                                        state="disabled",
                                        command=self._start_batch)
        self._batch_btn.grid(row=3, padx=12, pady=(0, 12), sticky="ew")

        self._batch_files = []
        self._batch_output_dir = None

    def _build_right_panel(self):
        right = ctk.CTkFrame(self, fg_color=SURFACE,
                             corner_radius=12, border_width=1,
                             border_color=BORDER)
        right.grid(row=1, column=1, sticky="nsew", padx=(0, 16), pady=16)
        right.grid_columnconfigure(0, weight=1)

        ctk.CTkLabel(right, text="LIVE PREVIEW",
                     font=FONT_MONO, text_color=MUTED
                     ).grid(row=0, column=0, padx=16, pady=(16, 8), sticky="w")

        # Preview canvas
        self._preview = PreviewCanvas(right, width=320, height=180)
        self._preview.grid(row=1, column=0, padx=16, pady=(0, 4), sticky="ew")

        # Info chips
        info = ctk.CTkFrame(right, fg_color="transparent")
        info.grid(row=2, column=0, padx=16, pady=8, sticky="ew")
        info.grid_columnconfigure((0, 1), weight=1)

        self._info_res = self._chip(info, "Resolution", "1280 × 720", 0, 0)
        self._info_ar  = self._chip(info, "Aspect Ratio", "16:9", 0, 1)
        self._info_fps = self._chip(info, "Frame Rate", "30 fps", 1, 0)
        self._chip(info, "Output", "H.264 / AAC", 1, 1)

        # Divider
        ctk.CTkFrame(right, fg_color=BORDER, height=1
                     ).grid(row=3, column=0, padx=16, pady=8, sticky="ew")

        # Output file
        ctk.CTkLabel(right, text="OUTPUT FILE",
                     font=FONT_MONO, text_color=MUTED
                     ).grid(row=4, column=0, padx=16, pady=(0, 6), sticky="w")

        out_row = ctk.CTkFrame(right, fg_color="transparent")
        out_row.grid(row=5, column=0, padx=16, sticky="ew")
        out_row.grid_columnconfigure(0, weight=1)

        self._out_var = ctk.StringVar(value="")
        self._out_entry = ctk.CTkEntry(out_row, textvariable=self._out_var,
                                       placeholder_text="output.mp4",
                                       font=FONT_MONO, fg_color=SURFACE2,
                                       border_color=BORDER, height=34)
        self._out_entry.grid(row=0, column=0, padx=(0, 6), sticky="ew")

        ctk.CTkButton(out_row, text="…", width=36, height=34,
                      fg_color=SURFACE2, hover_color="#1e2535",
                      border_width=1, border_color=BORDER, font=FONT_BODY,
                      command=self._browse_output
                      ).grid(row=0, column=1)

        # Convert button
        self._convert_btn = ctk.CTkButton(
            right, text="▶   Convert to MP4",
            font=("Segoe UI", 13, "bold"),
            height=46, corner_radius=10,
            fg_color=ACCENT, hover_color="#c73652",
            text_color="white",
            state="disabled",
            command=self._start_convert
        )
        self._convert_btn.grid(row=6, column=0, padx=16, pady=(12, 0), sticky="ew")

        # Cancel button
        self._cancel_btn = ctk.CTkButton(
            right, text="✕  Cancel",
            font=FONT_BODY, height=34, corner_radius=8,
            fg_color=SURFACE2, hover_color="#1e2535",
            border_width=1, border_color=BORDER,
            text_color=MUTED, state="disabled",
            command=self._cancel
        )
        self._cancel_btn.grid(row=7, column=0, padx=16, pady=(6, 0), sticky="ew")

        # Progress
        ctk.CTkLabel(right, text="PROGRESS",
                     font=FONT_MONO, text_color=MUTED
                     ).grid(row=8, column=0, padx=16, pady=(14, 4), sticky="w")

        self._progress_bar = ctk.CTkProgressBar(right, height=8,
                                                 progress_color=ACCENT2,
                                                 fg_color=SURFACE2)
        self._progress_bar.set(0)
        self._progress_bar.grid(row=9, column=0, padx=16, sticky="ew")

        self._progress_lbl = ctk.CTkLabel(right, text="Waiting for input…",
                                           font=FONT_MONO, text_color=MUTED)
        self._progress_lbl.grid(row=10, column=0, padx=16, pady=(4, 0), sticky="w")

        self._pct_lbl = ctk.CTkLabel(right, text="0%",
                                      font=("Consolas", 11, "bold"),
                                      text_color=ACCENT2)
        self._pct_lbl.grid(row=10, column=0, padx=16, pady=(4, 0), sticky="e")

        # Status / open button
        self._status_frame = ctk.CTkFrame(right, fg_color="transparent")
        self._status_frame.grid(row=11, column=0, padx=16, pady=(8, 16), sticky="ew")
        self._status_frame.grid_columnconfigure(0, weight=1)

        self._open_btn = ctk.CTkButton(
            self._status_frame, text="📂  Open Output Folder",
            font=FONT_BODY, height=34, corner_radius=8,
            fg_color=ACCENT3, hover_color="#00a882",
            text_color="#000000", state="disabled",
            command=self._open_output_folder
        )
        self._open_btn.grid(row=0, sticky="ew")

    # ── Helpers ────────────────────────────────────────────────────────────────
    def _section(self, parent, title, row):
        f = ctk.CTkFrame(parent, fg_color="transparent")
        f.grid(row=row, column=0, sticky="ew", pady=(8, 6))
        f.grid_columnconfigure(1, weight=1)
        ctk.CTkLabel(f, text=title.upper(),
                     font=("Consolas", 10, "bold"), text_color=MUTED
                     ).grid(row=0, column=0, sticky="w")
        ctk.CTkFrame(f, fg_color=BORDER, height=1
                     ).grid(row=0, column=1, padx=(8, 0), sticky="ew")
        return row + 1

    def _lbl_field(self, parent, text, row, col):
        ctk.CTkLabel(parent, text=text,
                     font=("Consolas", 10), text_color=MUTED
                     ).grid(row=row, column=col, sticky="w", padx=(0, 4))

    def _chip(self, parent, label, value, row, col):
        f = ctk.CTkFrame(parent, fg_color=SURFACE2,
                         corner_radius=6, border_width=1, border_color=BORDER)
        f.grid(row=row, column=col, padx=(0, 6), pady=(0, 6), sticky="ew")
        ctk.CTkLabel(f, text=label, font=("Consolas", 9), text_color=MUTED
                     ).pack(anchor="w", padx=8, pady=(6, 0))
        v_lbl = ctk.CTkLabel(f, text=value, font=("Segoe UI", 12, "bold"), text_color=TEXT)
        v_lbl.pack(anchor="w", padx=8, pady=(0, 6))
        return v_lbl

    # ── Events ─────────────────────────────────────────────────────────────────
    def _on_audio_selected(self, path):
        if not self._out_var.get():
            suggested = str(Path(path).with_suffix(".mp4"))
            self._out_var.set(suggested)
        self._convert_btn.configure(state="normal")
        self._refresh_preview()

    def _on_image_selected(self, path):
        # Auto-switch background type to Image when user uploads one
        self._bg_type.set("Image")
        self._on_bg_type_change("Image")
        self._refresh_preview()

    def _on_bg_type_change(self, val):
        self._bg_colors_frame.grid_remove()
        self._solid_frame.grid_remove()
        if val == "Gradient":
            self._bg_colors_frame.grid()
        elif val == "Solid Color":
            self._solid_frame.grid(row=self._bg_colors_frame.grid_info().get("row", 5),
                                   column=0, sticky="ew", pady=(0, 12))
        self._refresh_preview()

    def _browse_output(self):
        path = filedialog.asksaveasfilename(
            defaultextension=".mp4",
            filetypes=[("MP4 Video", "*.mp4")],
            initialfile="output.mp4"
        )
        if path:
            self._out_var.set(path)

    def _build_config(self) -> ConversionConfig:
        fps_map = {"24fps": 24, "30fps": 30, "60fps": 60}
        bg_map  = {"Gradient": "gradient", "Solid Color": "solid", "Image": "image"}
        viz_map = {"Bars": "bars", "Circular": "circular"}
        pos_map = {"Top": "top", "Center": "center", "Bottom": "bottom"}

        return ConversionConfig(
            resolution=self._res.get(),
            aspect_ratio=self._ar.get(),
            fps=fps_map.get(self._fps.get(), 30),
            bg_type=bg_map.get(self._bg_type.get(), "gradient"),
            bg_color=self._solid_color.get(),
            bg_gradient_start=self._grad_start.get(),
            bg_gradient_end=self._grad_end.get(),
            image_path=self._image_drop.get(),
            visualizer_enabled=self._viz_enabled.get(),
            visualizer_type=viz_map.get(self._viz_type.get(), "bars"),
            visualizer_color=self._viz_color.get(),
            title=self._title_var.get(),
            subtitle=self._subtitle_var.get(),
            text_position=pos_map.get(self._text_pos.get(), "bottom"),
            logo_path=self._logo_drop.get(),
        )

    def _refresh_preview(self):
        try:
            cfg = self._build_config()
            # Update info chips
            dims = cfg.get_dimensions()
            self._info_res.configure(text=f"{dims[0]} × {dims[1]}")
            self._info_ar.configure(text=cfg.aspect_ratio)
            fps_map = {"24fps": 24, "30fps": 30, "60fps": 60}
            self._info_fps.configure(text=f"{fps_map.get(self._fps.get(), 30)} fps")
            # Update canvas
            self._preview.update_config(cfg)
        except Exception:
            pass

    # ── Conversion ─────────────────────────────────────────────────────────────
    def _start_convert(self):
        audio = self._audio_drop.get()
        output = self._out_var.get().strip()
        if not audio:
            self._show_error("Please select an MP3 or WAV file first.")
            return
        if not output:
            self._show_error("Please specify an output file path.")
            return

        self._cancel_flag = False
        cfg = self._build_config()
        self._convert_btn.configure(state="disabled")
        self._cancel_btn.configure(state="normal")
        self._open_btn.configure(state="disabled")
        self._progress_bar.set(0)

        def run():
            try:
                converter = AudioToMP4Converter(cfg)
                converter.convert(
                    audio, output,
                    progress_cb=self._on_progress,
                    cancel_flag=lambda: self._cancel_flag
                )
                self.after(0, self._on_done, output)
            except Exception as e:
                self.after(0, self._on_error, str(e))

        self._job_thread = threading.Thread(target=run, daemon=True)
        self._job_thread.start()

    def _cancel(self):
        self._cancel_flag = True
        self._progress_lbl.configure(text="Cancelling…", text_color=ACCENT)
        self._cancel_btn.configure(state="disabled")

    def _on_progress(self, pct, msg):
        self.after(0, lambda: self._progress_bar.set(pct / 100))
        self.after(0, lambda: self._progress_lbl.configure(text=msg, text_color=MUTED))
        self.after(0, lambda: self._pct_lbl.configure(text=f"{pct}%"))

    def _on_done(self, output_path):
        self._progress_bar.set(1.0)
        self._pct_lbl.configure(text="100%", text_color=ACCENT3)
        self._progress_lbl.configure(text="✓  Conversion complete!", text_color=ACCENT3)
        self._convert_btn.configure(state="normal")
        self._cancel_btn.configure(state="disabled")
        self._open_btn.configure(state="normal")
        self._last_output = output_path

        # Success popup
        dialog = ctk.CTkToplevel(self)
        dialog.title("Done!")
        dialog.geometry("340x160")
        dialog.configure(fg_color=SURFACE)
        dialog.grab_set()
        ctk.CTkLabel(dialog, text="✅  Video created successfully!",
                     font=FONT_H2, text_color=ACCENT3).pack(pady=(24, 8))
        ctk.CTkLabel(dialog, text=Path(output_path).name,
                     font=FONT_MONO, text_color=TEXT).pack()
        ctk.CTkButton(dialog, text="OK", width=100, fg_color=ACCENT3,
                      text_color="#000", hover_color="#00a882",
                      command=dialog.destroy).pack(pady=16)

    def _on_error(self, msg):
        self._progress_lbl.configure(text=f"Error: {msg[:60]}", text_color=ACCENT)
        self._convert_btn.configure(state="normal")
        self._cancel_btn.configure(state="disabled")
        self._show_error(msg)

    def _open_output_folder(self):
        path = getattr(self, "_last_output", None) or self._out_var.get()
        if path:
            folder = str(Path(path).parent)
            if sys.platform == "win32":
                os.startfile(folder)
            else:
                import subprocess
                subprocess.Popen(["xdg-open", folder])

    def _show_error(self, msg):
        dialog = ctk.CTkToplevel(self)
        dialog.title("Error")
        dialog.geometry("400x180")
        dialog.configure(fg_color=SURFACE)
        dialog.grab_set()
        ctk.CTkLabel(dialog, text="⚠  Error", font=FONT_H2, text_color=ACCENT).pack(pady=(20, 8))
        ctk.CTkLabel(dialog, text=msg, font=FONT_SMALL, text_color=TEXT,
                     wraplength=360).pack(padx=20)
        ctk.CTkButton(dialog, text="OK", width=100, fg_color=ACCENT,
                      hover_color="#c73652", command=dialog.destroy).pack(pady=16)

    # ── Batch ──────────────────────────────────────────────────────────────────
    def _batch_select(self):
        files = filedialog.askopenfilenames(filetypes=[
            ("Audio Files", "*.mp3 *.wav"),
            ("MP3 Audio", "*.mp3"),
            ("WAV Audio", "*.wav"),
        ])
        if files:
            self._batch_files = list(files)
            self._batch_lbl.configure(
                text=f"{len(files)} file(s) selected", text_color=ACCENT3)
            if self._batch_output_dir:
                self._batch_btn.configure(state="normal")

    def _batch_output_select(self):
        d = filedialog.askdirectory(title="Select Output Folder")
        if d:
            self._batch_output_dir = d
            self._batch_lbl.configure(
                text=f"{len(self._batch_files)} file(s)  →  {Path(d).name}/",
                text_color=ACCENT3)
            if self._batch_files:
                self._batch_btn.configure(state="normal")

    def _start_batch(self):
        if not self._batch_files or not self._batch_output_dir:
            return
        self._batch_btn.configure(state="disabled", text="Processing…")
        cfg = self._build_config()
        files = self._batch_files[:]
        out_dir = self._batch_output_dir

        def run():
            for idx, f in enumerate(files):
                name = Path(f).stem + ".mp4"
                output = str(Path(out_dir) / name)

                def progress(pct, msg, i=idx, total=len(files)):
                    overall = int((i + pct / 100) / total * 100)
                    self.after(0, lambda p=overall, m=f"[{i+1}/{total}] {msg}":
                               self._on_progress(p, m))

                try:
                    c = AudioToMP4Converter(cfg)
                    c.convert(f, output, progress_cb=progress)
                except Exception as e:
                    self.after(0, lambda err=str(e): self._on_error(err))

            self.after(0, self._batch_done, out_dir)

        threading.Thread(target=run, daemon=True).start()

    def _batch_done(self, out_dir):
        self._batch_btn.configure(state="normal", text="▶  Batch Convert")
        self._last_output = out_dir
        self._open_btn.configure(state="normal")
        self._on_progress(100, f"✓ Batch complete — {len(self._batch_files)} files")


# ── Entry Point ────────────────────────────────────────────────────────────────
def main():
    app = WaveForgeApp()
    app.mainloop()


if __name__ == "__main__":
    main()
