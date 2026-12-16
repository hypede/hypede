#!/usr/bin/env python3
"""Встроенная тема «Big Screen»: обои, звуки и стили для большого экрана."""

import base64
import importlib.util
import json
import subprocess
import tempfile
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parent.parent
spec = importlib.util.spec_from_file_location("sounds", ROOT / "tools/gen-sounds.py")
snd = importlib.util.module_from_spec(spec)
spec.loader.exec_module(snd)

ACCENT = "#3d9eff"

WALLPAPER = """<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 3840 2160">
  <defs>
    <linearGradient id="sky" x1="0" y1="0" x2="0.4" y2="1">
      <stop offset="0" stop-color="#0a1222"/>
      <stop offset="0.55" stop-color="#101d36"/>
      <stop offset="1" stop-color="#0b1426"/>
    </linearGradient>
    <radialGradient id="glow" cx="0.78" cy="0.18" r="0.55">
      <stop offset="0" stop-color="#3d9eff" stop-opacity="0.38"/>
      <stop offset="1" stop-color="#3d9eff" stop-opacity="0"/>
    </radialGradient>
    <radialGradient id="warm" cx="0.12" cy="0.95" r="0.5">
      <stop offset="0" stop-color="#7a5cff" stop-opacity="0.30"/>
      <stop offset="1" stop-color="#7a5cff" stop-opacity="0"/>
    </radialGradient>
    <linearGradient id="beam" x1="0" y1="0" x2="1" y2="0">
      <stop offset="0" stop-color="#ffffff" stop-opacity="0"/>
      <stop offset="0.5" stop-color="#9fd0ff" stop-opacity="0.10"/>
      <stop offset="1" stop-color="#ffffff" stop-opacity="0"/>
    </linearGradient>
  </defs>
  <rect width="3840" height="2160" fill="url(#sky)"/>
  <rect width="3840" height="2160" fill="url(#glow)"/>
  <rect width="3840" height="2160" fill="url(#warm)"/>
  <g transform="rotate(-18 1920 1080)">
    <rect x="-600" y="700" width="5040" height="70" fill="url(#beam)"/>
    <rect x="-600" y="960" width="5040" height="26" fill="url(#beam)"/>
    <rect x="-600" y="1380" width="5040" height="140" fill="url(#beam)" opacity="0.6"/>
  </g>
</svg>
"""

CSS = f"""
.hypede-launcher-menu.fullscreen .popup-menu-content {{
  background-gradient-direction: vertical;
  background-gradient-start: rgba(10, 18, 34, 0.97);
  background-gradient-end: rgba(18, 30, 54, 0.97);
}}
.hypede-launcher.fullscreen {{ padding: 72px 112px 32px 112px; spacing: 36px; }}
.hypede-launcher.fullscreen .hypede-launcher-search {{
  width: 760px; min-height: 60px; font-size: 15pt; border-radius: 14px;
  color: #e8eef7; background-color: rgba(255, 255, 255, 0.08);
}}
.hypede-launcher.fullscreen .hypede-launcher-app {{
  padding: 20px 12px 16px 12px; margin: 6px; border-radius: 16px;
  background-color: rgba(255, 255, 255, 0.05); transition-duration: 120ms;
}}
.hypede-launcher.fullscreen .hypede-launcher-app:hover,
.hypede-launcher.fullscreen .hypede-launcher-app:focus {{
  background-color: rgba(61, 158, 255, 0.24);
  box-shadow: 0 0 0 3px {ACCENT}, 0 10px 28px rgba(61, 158, 255, 0.35);
}}
.hypede-launcher.fullscreen .hypede-launcher-app-label {{ font-size: 11.5pt; font-weight: 600; color: #e8eef7; max-width: 136px; }}
.hypede-launcher-section-title {{ font-size: 13pt; font-weight: 700; color: #9fb3d1; }}
.hypede-launcher-chip {{ border-radius: 12px; background-color: rgba(255, 255, 255, 0.07); }}
#panel.hypede-shelf {{
  background-gradient-direction: vertical;
  background-gradient-start: rgba(14, 22, 40, 0.96);
  background-gradient-end: rgba(10, 16, 30, 0.96);
  border-bottom: 1px solid rgba(255, 255, 255, 0.06);
}}
.hypede-shelf-item {{ border-radius: 12px; }}
.hypede-shelf-item:hover {{ background-color: rgba(61, 158, 255, 0.20); }}
.quick-settings, .datemenu-popover, .popup-menu-content {{ background-color: rgba(16, 26, 46, 0.97); }}
.quick-toggle {{ border-radius: 14px; }}
.quick-toggle:checked {{ background-color: {ACCENT}; color: #04111f; }}
"""


# Звуки: короткие «стеклянные» щипки и мягкий низ, громче обычных — для телевизора

def pluck(freq, duration=0.6, decay=0.12):
    x = snd.t(duration)
    tone = np.sin(2 * np.pi * freq * x) + 0.35 * np.sin(4 * np.pi * freq * x) + 0.12 * np.sin(6 * np.pi * freq * x)
    return snd.attack(tone * np.exp(-x / decay), 0.003)


def whoomp(duration=0.9):
    x = snd.t(duration)
    sweep = np.sin(2 * np.pi * (60 + 90 * np.exp(-x / 0.15)) * x)
    return snd.attack(sweep * np.exp(-x / 0.25), 0.01)


def arp(names, step=0.07, decay=0.14, total=None):
    parts = [(i * step, pluck(snd.note(n), 0.7, decay), 1 - 0.1 * i) for i, n in enumerate(names)]
    return snd.sequence(parts, total or step * len(names) + 0.7)


def play(signal, lufs=-21):
    return snd.finish(snd.room(signal, 0.12, 0.4), lufs)


SOUNDS = {
    "desktop-login": lambda: play(snd.sequence([(0, whoomp(), 0.9), (0.1, arp(["E5", "B5", "E6"], 0.09, 0.3), 0.8)], 1.4), -19),
    "desktop-logout": lambda: play(arp(["E6", "B5", "E5"], 0.09, 0.25), -22),
    "message-new-instant": lambda: play(arp(["B5", "E6"], 0.06)),
    "message": lambda: play(arp(["B5", "E6"], 0.06)),
    "bell": lambda: play(pluck(snd.note("A5"), 0.5, 0.1)),
    "window-attention": lambda: play(pluck(snd.note("A5"), 0.5, 0.1)),
    "dialog-information": lambda: play(pluck(snd.note("E6"), 0.5, 0.1), -22),
    "dialog-warning": lambda: play(arp(["G5", "G5"], 0.12, 0.08), -21),
    "dialog-error": lambda: play(arp(["D5", "A4"], 0.1, 0.12), -20),
    "complete": lambda: play(arp(["E5", "G#5", "B5", "E6"], 0.05, 0.12)),
    "device-added": lambda: play(arp(["B5", "E6"], 0.05, 0.08), -22),
    "device-removed": lambda: play(arp(["E6", "B5"], 0.05, 0.08), -22),
    "audio-volume-change": lambda: play(pluck(snd.note("E6"), 0.15, 0.03), -26),
    "screen-capture": lambda: play(snd.sequence([(0, snd.strike(0.12, snd.rng(), 2000, 8000), 0.6),
                                                 (0.03, pluck(snd.note("B6"), 0.3, 0.05), 0.5)], 0.4), -24),
    "trash-empty": lambda: play(snd.filtered(snd.noise(0.4, snd.rng()) * np.exp(-snd.t(0.4) / 0.08), 300, 2500), -26),
}


def encode(samples):
    with tempfile.TemporaryDirectory() as d:
        wav, oga = Path(d) / "s.wav", Path(d) / "s.oga"
        snd.write_wav(wav, samples)
        subprocess.run(["ffmpeg", "-loglevel", "error", "-y", "-i", str(wav), "-c:a", "libvorbis", "-q:a", "3", str(oga)],
                       check=True)
        return base64.b64encode(oga.read_bytes()).decode()


def main():
    (ROOT / "assets/wallpapers/bigscreen.svg").write_text(WALLPAPER)
    wall = "file:///usr/share/hypede/wallpapers/bigscreen.svg"
    theme = {
        "hypede-theme": 2,
        "name": "Big Screen",
        "author": "HypeDE",
        "description": "For the TV and a gamepad: dark blue, a full-screen launcher with big tiles and its own sounds.",
        "colors": {"scheme": "prefer-dark", "gnome-accent": "blue", "accent": ACCENT, "shelf": "#0e1628", "menus": "#101a2e"},
        "wallpaper": {"light": wall, "dark": wall, "fit": "zoom"},
        "shelf": {"position": "top", "alignment": "start", "style": "full", "size": 64, "icon-size": 44,
                  "opacity": 96, "indicator": "line", "show-date": False},
        "launcher": {"style": "fullscreen", "columns": 6, "icon-size": 96, "labels": True, "opacity": 97},
        "windows": {"corner-radius": 16, "notifications": "top-right"},
        "lockscreen": {"style": "hypede", "clock": "digital", "clock-color": "#e8eef7", "waves": False},
        "fonts": {"interface": "Roboto Medium 12"},
        "shell-css": CSS.strip() + "\n",
        "sound-files": {f"{name}.oga": encode(func()) for name, func in SOUNDS.items()},
    }
    out = ROOT / "data/themes/bigscreen.json"
    out.write_text(json.dumps(theme, ensure_ascii=False, indent=2) + "\n")
    print(f"{out.relative_to(ROOT)}: {out.stat().st_size >> 10} КБ, звуков {len(SOUNDS)}")


if __name__ == "__main__":
    main()
