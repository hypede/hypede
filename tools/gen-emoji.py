#!/usr/bin/env python3
"""Эмодзи HypeOS."""

from __future__ import annotations

import shutil
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
OUT = ROOT / "data/emoji/svg"

INK = "#3b2a1a"
FACE = ("#ffe27a", "#ffc233")
ANGRY = ("#ff9b6b", "#e64a2e")
RED = "#ef4444"
VIOLET = "#7c3aed"
BLUE = "#4aa3ff"
GREEN = "#22c55e"
AMBER = "#f59e0b"

HEADER = ('<svg xmlns="http://www.w3.org/2000/svg" width="128" height="128" viewBox="0 0 128 128">\n'
          '<!-- HypeOS emoji «{name}». SPDX-License-Identifier: GPL-3.0-or-later -->\n')


def svg(name: str, body: str, defs: str = "") -> str:
    d = f"<defs>{defs}</defs>\n" if defs else ""
    return HEADER.format(name=name) + d + body + "\n</svg>\n"


def grad(gid: str, top: str, bottom: str) -> str:
    return (f'<linearGradient id="{gid}" x1="0" y1="0" x2="0" y2="1">'
            f'<stop offset="0" stop-color="{top}"/><stop offset="1" stop-color="{bottom}"/></linearGradient>')


def face(colors=FACE) -> tuple[str, str]:
    defs = grad("f", *colors)
    body = ('<ellipse cx="64" cy="118" rx="38" ry="5" fill="#000" opacity="0.12"/>'
            '<circle cx="64" cy="62" r="56" fill="url(#f)"/>'
            '<ellipse cx="46" cy="30" rx="18" ry="9" fill="#fff" opacity="0.35" transform="rotate(-25 46 30)"/>')
    return defs, body


def eyes(rx=6, ry=9, y=54, dx=20) -> str:
    return (f'<ellipse cx="{64 - dx}" cy="{y}" rx="{rx}" ry="{ry}" fill="{INK}"/>'
            f'<ellipse cx="{64 + dx}" cy="{y}" rx="{rx}" ry="{ry}" fill="{INK}"/>')


def arc_eyes(y=56, up=True) -> str:
    k = -10 if up else 10
    return (f'<path d="M34 {y} Q44 {y + k} 54 {y}" fill="none" stroke="{INK}" stroke-width="6" stroke-linecap="round"/>'
            f'<path d="M74 {y} Q84 {y + k} 94 {y}" fill="none" stroke="{INK}" stroke-width="6" stroke-linecap="round"/>')


def stroke(d: str, width=6, color=INK) -> str:
    return f'<path d="{d}" fill="none" stroke="{color}" stroke-width="{width}" stroke-linecap="round" stroke-linejoin="round"/>'


SMILE = stroke("M40 78 Q64 100 88 78")
GRIN = ('<path d="M34 72 Q64 112 94 72 Z" fill="#5a2e1b"/>'
        '<path d="M38 73 Q64 80 90 73 L88 79 Q64 86 40 79 Z" fill="#fff"/>'
        '<path d="M46 94 Q64 104 82 94 Q64 98 46 94 Z" fill="#ff7a8a"/>')


def heart(cx, cy, s, color=RED) -> str:
    return (f'<path transform="translate({cx} {cy}) scale({s})" fill="{color}" '
            'd="M0 12 C-10 5 -14 -1 -14 -6 C-14 -11 -10 -14 -6 -14 C-3 -14 -1 -12 0 -10 C1 -12 3 -14 6 -14 C10 -14 14 -11 14 -6 C14 -1 10 5 0 12 Z"/>')


def star(cx, cy, r, color="#ffb300", inner=0.45) -> str:
    import math
    pts = []
    for i in range(10):
        a = math.pi / 2 + i * math.pi / 5
        rr = r if i % 2 == 0 else r * inner
        pts.append(f"{cx + rr * math.cos(a):.1f},{cy - rr * math.sin(a):.1f}")
    return f'<polygon points="{" ".join(pts)}" fill="{color}" stroke="{color}" stroke-width="2" stroke-linejoin="round"/>'


def sparkle(cx, cy, r, color="#ffd34e") -> str:
    q = r * 0.22
    return (f'<path fill="{color}" d="M{cx} {cy - r} Q{cx + q} {cy - q} {cx + r} {cy} '
            f'Q{cx + q} {cy + q} {cx} {cy + r} Q{cx - q} {cy + q} {cx - r} {cy} Q{cx - q} {cy - q} {cx} {cy - r} Z"/>')


def badge(text: str, bg: str, fg: str, size=34) -> tuple[str, str]:
    body = ('<ellipse cx="64" cy="112" rx="50" ry="5" fill="#000" opacity="0.12"/>'
            f'<rect x="6" y="34" width="116" height="62" rx="20" fill="{bg}"/>'
            f'<text x="64" y="{65 + size * 0.36:.0f}" text-anchor="middle" font-family="JetBrains Mono, DejaVu Sans Mono, monospace" '
            f'font-weight="800" font-size="{size}" fill="{fg}">{text}</text>')
    return "", body


def faces() -> dict[str, tuple[str, str]]:
    d, base = face()
    da, angry_base = face(ANGRY)
    tear = ('<path d="M18 62 Q10 76 18 82 Q26 76 18 62 Z" fill="{c}"/>'
            '<path d="M110 62 Q102 76 110 82 Q118 76 110 62 Z" fill="{c}"/>').format(c=BLUE)
    cheeks = '<ellipse cx="34" cy="72" rx="10" ry="6" fill="#ff7a8a" opacity="0.55"/>' \
             '<ellipse cx="94" cy="72" rx="10" ry="6" fill="#ff7a8a" opacity="0.55"/>'
    return {
        "smile": (d, base + eyes() + SMILE),
        "grin": (d, base + eyes(ry=10) + GRIN),
        "joy": (d, base + arc_eyes() + GRIN + tear),
        "blush": (d, base + arc_eyes() + cheeks + SMILE),
        "wink": (d, base + stroke("M34 56 Q44 48 54 56") + '<ellipse cx="84" cy="54" rx="6" ry="9" fill="#3b2a1a"/>'
                 + stroke("M40 78 Q64 98 86 80")),
        "heart-eyes": (d, base + heart(44, 56, 1.1) + heart(84, 56, 1.1) + GRIN),
        "star-struck": (d, base + star(44, 54, 13) + star(84, 54, 13) + GRIN),
        "cool": (d, base + '<path d="M20 44 H108 V52 Q104 72 86 72 Q70 72 66 54 H62 Q58 72 42 72 Q24 72 20 52 Z" fill="#1f2937"/>'
                 '<path d="M30 50 L40 50 L30 60 Z" fill="#fff" opacity="0.5"/>' + SMILE),
        "nerd": (d, base + '<circle cx="44" cy="54" r="14" fill="#fff" stroke="#1f2937" stroke-width="5"/>'
                 '<circle cx="84" cy="54" r="14" fill="#fff" stroke="#1f2937" stroke-width="5"/>'
                 + stroke("M58 54 H70", 5, "#1f2937") + eyes(5, 6) +
                 '<path d="M42 80 Q64 98 86 80 Z" fill="#5a2e1b"/><rect x="58" y="80" width="12" height="9" rx="2" fill="#fff"/>'),
        "thinking": (d, base + stroke("M32 38 Q42 30 54 36", 5) + stroke("M76 40 L94 42", 5) + eyes() +
                     stroke("M50 86 L80 80") +
                     f'<text x="104" y="30" font-family="DejaVu Sans, sans-serif" font-weight="800" font-size="30" fill="{VIOLET}">?</text>'),
        "neutral": (d, base + eyes() + stroke("M46 84 H82")),
        "smirk": (d, base + stroke("M34 52 H54", 6) + stroke("M74 52 H94", 6) + stroke("M50 84 Q72 88 86 74")),
        "eyeroll": (d, base + '<circle cx="44" cy="54" r="13" fill="#fff"/><circle cx="84" cy="54" r="13" fill="#fff"/>'
                    '<circle cx="46" cy="46" r="6" fill="#3b2a1a"/><circle cx="86" cy="46" r="6" fill="#3b2a1a"/>'
                    + stroke("M48 86 H80")),
        "sad": (d, base + eyes() + stroke("M44 90 Q64 74 84 90") + stroke("M32 40 L50 34", 5) + stroke("M96 40 L78 34", 5)),
        "cry": (d, base + arc_eyes(56, False) + stroke("M44 92 Q64 76 84 92") +
                f'<path d="M36 62 Q30 84 36 104 Q44 84 42 62 Z" fill="{BLUE}"/>'
                f'<path d="M92 62 Q98 84 92 104 Q84 84 86 62 Z" fill="{BLUE}"/>'),
        "angry": (da, angry_base + stroke("M30 38 L54 48", 6) + stroke("M98 38 L74 48", 6) + eyes(6, 7, 58)
                  + stroke("M44 92 Q64 78 84 92")),
        "surprised": (d, base + eyes(7, 10, 50) + '<ellipse cx="64" cy="86" rx="12" ry="15" fill="#5a2e1b"/>'),
        "sleepy": (d, base + arc_eyes(58, False) + '<ellipse cx="64" cy="86" rx="7" ry="5" fill="#5a2e1b"/>'
                   f'<text x="88" y="34" font-family="DejaVu Sans, sans-serif" font-weight="800" font-size="22" fill="{VIOLET}">z</text>'
                   f'<text x="100" y="20" font-family="DejaVu Sans, sans-serif" font-weight="800" font-size="16" fill="{VIOLET}">z</text>'),
        "party": (d, base + arc_eyes() + GRIN +
                  f'<path d="M18 30 L44 4 L50 38 Z" fill="{VIOLET}"/><path d="M26 22 L46 16 L48 26 Z" fill="#ffd34e"/>'
                  '<circle cx="44" cy="4" r="5" fill="#ff7a8a"/>'
                  f'<rect x="96" y="12" width="6" height="12" rx="2" fill="{BLUE}" transform="rotate(30 99 18)"/>'
                  f'<rect x="108" y="34" width="6" height="12" rx="2" fill="{GREEN}" transform="rotate(-20 111 40)"/>'
                  '<rect x="12" y="66" width="6" height="12" rx="2" fill="#ff7a8a" transform="rotate(20 15 72)"/>'),
        "upside-down": (d, f'<g transform="rotate(180 64 62)">{base}{eyes()}{SMILE}</g>'),
    }


def symbols() -> dict[str, tuple[str, str]]:
    shadow = '<ellipse cx="64" cy="118" rx="36" ry="5" fill="#000" opacity="0.12"/>'
    items = {
        "heart": ("", shadow + heart(64, 62, 3.9)),
        "heart-violet": ("", shadow + heart(64, 62, 3.9, VIOLET)),
        "broken-heart": ("", shadow + '<g>' + heart(64, 62, 3.9) + '</g>'
                         + stroke("M64 22 L56 44 L70 60 L58 82 L64 104", 6, "#fff")),
        "fire": (grad("fire", "#ffd34e", "#ff5a1f"), shadow +
                 '<path d="M64 8 C80 30 100 44 98 76 C96 102 80 114 64 114 C46 114 30 102 30 78 C30 58 42 48 46 34 '
                 'C52 46 56 50 60 52 C60 36 58 22 64 8 Z" fill="url(#fire)"/>'
                 '<path d="M64 62 C74 74 82 82 80 96 C78 106 72 112 64 112 C56 112 48 106 48 96 C48 84 58 76 64 62 Z" fill="#fff3b0"/>'),
        "sparkles": ("", sparkle(54, 66, 40) + sparkle(98, 30, 16, "#ffe27a") + sparkle(100, 96, 12, VIOLET)),
        "star": ("", shadow + star(64, 62, 52, "#ffc233", 0.48)),
        "check": ("", shadow + f'<circle cx="64" cy="62" r="54" fill="{GREEN}"/>' + stroke("M38 64 L56 82 L92 44", 12, "#fff")),
        "cross": ("", shadow + f'<circle cx="64" cy="62" r="54" fill="{RED}"/>' + stroke("M44 42 L84 82 M84 42 L44 82", 12, "#fff")),
        "warning": ("", shadow + f'<path d="M64 10 L120 108 H8 Z" fill="{AMBER}" stroke="{AMBER}" stroke-width="10" stroke-linejoin="round"/>'
                    + stroke("M64 44 V76", 11, "#fff") + '<circle cx="64" cy="94" r="6" fill="#fff"/>'),
        "question": ("", shadow + f'<circle cx="64" cy="62" r="54" fill="{VIOLET}"/>'
                     + stroke("M46 48 Q46 30 64 30 Q82 30 82 46 Q82 58 64 64 V74", 11, "#fff") + '<circle cx="64" cy="92" r="7" fill="#fff"/>'),
        "thumbs-up": ("", shadow + '<rect x="14" y="58" width="22" height="54" rx="6" fill="#4b5563"/>'
                      '<path d="M40 60 L62 22 Q68 12 76 16 Q84 22 80 36 L76 52 H106 Q118 52 116 66 L108 104 Q106 112 96 112 H40 Z" '
                      'fill="#ffc233"/>' + stroke("M84 72 H110 M82 88 H106", 5, "#e0a21a")),
        "rocket": (grad("rk", "#ffffff", "#d7def0"), shadow +
                   '<path d="M64 6 C86 22 92 50 86 82 H42 C36 50 42 22 64 6 Z" fill="url(#rk)"/>'
                   f'<circle cx="64" cy="44" r="12" fill="{BLUE}" stroke="#1e3a8a" stroke-width="4"/>'
                   f'<path d="M42 62 L24 86 L42 86 Z M86 62 L104 86 L86 86 Z" fill="{RED}"/>'
                   '<path d="M50 84 Q64 120 78 84 Z" fill="#ff8a1f"/><path d="M56 84 Q64 104 72 84 Z" fill="#ffd34e"/>'),
        "bug": ("", shadow + f'<ellipse cx="64" cy="72" rx="34" ry="40" fill="{RED}"/>'
                '<circle cx="64" cy="34" r="16" fill="#1f2937"/>' + stroke("M64 34 V112", 4, "#1f2937") +
                '<circle cx="48" cy="62" r="7" fill="#1f2937"/><circle cx="80" cy="62" r="7" fill="#1f2937"/>'
                '<circle cx="50" cy="90" r="6" fill="#1f2937"/><circle cx="78" cy="90" r="6" fill="#1f2937"/>'
                + stroke("M30 60 L14 52 M30 80 L12 82 M98 60 L114 52 M98 80 L116 82 M56 22 L48 8 M72 22 L80 8", 5, "#1f2937")),
        "terminal": ("", shadow + '<rect x="8" y="14" width="112" height="96" rx="16" fill="#1f2937"/>'
                     '<rect x="8" y="14" width="112" height="22" rx="16" fill="#374151"/><rect x="8" y="26" width="112" height="10" fill="#374151"/>'
                     '<circle cx="24" cy="25" r="4" fill="#ef4444"/><circle cx="38" cy="25" r="4" fill="#f59e0b"/><circle cx="52" cy="25" r="4" fill="#22c55e"/>'
                     + stroke("M28 56 L46 70 L28 84", 8, "#4ade80") + stroke("M56 88 H86", 8, "#e5e7eb")),
        "hypeos": (grad("h", "#9f67ff", "#6d28d9"), shadow +
                   '<rect x="10" y="8" width="108" height="108" rx="30" fill="url(#h)"/>'
                   '<rect x="34" y="30" width="18" height="64" rx="9" fill="#fff"/>'
                   '<rect x="76" y="30" width="18" height="64" rx="9" fill="#ede4ff"/>'
                   '<rect x="40" y="54" width="44" height="16" rx="8" fill="#fff"/>'),
        "coffee": ("", shadow + '<path d="M22 46 H92 V88 Q92 112 66 112 H48 Q22 112 22 88 Z" fill="#fff" stroke="#d1d5db" stroke-width="3"/>'
                   + stroke("M92 58 Q114 58 112 76 Q110 92 92 92", 8, "#e5e7eb") +
                   '<path d="M28 50 H86 V60 H28 Z" fill="#7c4a2d"/>'
                   + stroke("M44 34 Q38 24 44 14 M60 34 Q54 24 60 14 M76 34 Q70 24 76 14", 5, "#cbd5e1")),
        "100": ("", f'<text x="64" y="78" text-anchor="middle" font-family="DejaVu Sans, sans-serif" font-style="italic" '
                f'font-weight="900" font-size="64" fill="{RED}" letter-spacing="-4">100</text>'
                + stroke("M16 92 Q64 84 114 92", 8, RED) + stroke("M24 106 Q64 98 104 106", 6, RED)),
        "eyes": ("", '<ellipse cx="40" cy="64" rx="26" ry="36" fill="#fff" stroke="#d1d5db" stroke-width="3"/>'
                 '<ellipse cx="88" cy="64" rx="26" ry="36" fill="#fff" stroke="#d1d5db" stroke-width="3"/>'
                 '<circle cx="30" cy="66" r="12" fill="#1f2937"/><circle cx="78" cy="66" r="12" fill="#1f2937"/>'
                 '<circle cx="26" cy="62" r="4" fill="#fff"/><circle cx="74" cy="62" r="4" fill="#fff"/>'),
        "package": ("", shadow + '<path d="M64 10 L114 34 V92 L64 116 L14 92 V34 Z" fill="#d9a066"/>'
                    '<path d="M64 10 L114 34 L64 58 L14 34 Z" fill="#ecc28f"/><path d="M64 58 V116 L114 92 V34 Z" fill="#c4874d"/>'
                    + stroke("M38 22 L88 46 V62", 7, "#f5deb3")),
        "penguin": ("", shadow + '<ellipse cx="64" cy="70" rx="40" ry="46" fill="#1f2937"/>'
                    '<ellipse cx="64" cy="80" rx="27" ry="34" fill="#fff"/>'
                    '<circle cx="52" cy="48" r="9" fill="#fff"/><circle cx="76" cy="48" r="9" fill="#fff"/>'
                    '<circle cx="54" cy="49" r="4" fill="#1f2937"/><circle cx="74" cy="49" r="4" fill="#1f2937"/>'
                    '<path d="M56 60 L72 60 L64 70 Z" fill="#ffb020"/>'
                    '<ellipse cx="46" cy="114" rx="12" ry="5" fill="#ffb020"/><ellipse cx="82" cy="114" rx="12" ry="5" fill="#ffb020"/>'),
        "loading": ("", '<circle cx="64" cy="64" r="44" fill="none" stroke="#e5e7eb" stroke-width="14"/>'
                    f'<path d="M64 20 A44 44 0 0 1 108 64" fill="none" stroke="{VIOLET}" stroke-width="14" stroke-linecap="round"/>'),
    }
    for name, text, bg, fg, size in (("sudo", "sudo", "#1f2937", "#4ade80", 34), ("btw", "btw", VIOLET, "#fff", 40),
                                     ("lgtm", "LGTM", GREEN, "#fff", 32), ("wip", "WIP", AMBER, "#3f2e00", 38),
                                     ("plus-one", "+1", BLUE, "#fff", 44)):
        items[name] = badge(text, bg, fg, size)
    return items


def main() -> None:
    png = None
    if "--png" in sys.argv:
        png = Path(sys.argv[sys.argv.index("--png") + 1])
    OUT.mkdir(parents=True, exist_ok=True)
    for old in OUT.glob("*.svg"):
        old.unlink()
    emoji = {**faces(), **symbols()}
    for name, (defs, body) in emoji.items():
        (OUT / f"{name}.svg").write_text(svg(name, body, defs), encoding="utf-8")
    print(f"{len(emoji)} эмодзи в {OUT.relative_to(ROOT)}")
    if png:
        if not shutil.which("rsvg-convert"):
            sys.exit("нужен rsvg-convert (пакет librsvg)")
        for size in (128, 512):
            (png / str(size)).mkdir(parents=True, exist_ok=True)
            for name in emoji:
                subprocess.run(["rsvg-convert", "-w", str(size), "-h", str(size), str(OUT / f"{name}.svg"),
                                "-o", str(png / str(size) / f"{name}.png")], check=True)
        print(f"PNG 128 и 512 в {png}")


if __name__ == "__main__":
    main()
