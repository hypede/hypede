#!/usr/bin/env python3
"""Собирает stylesheet-light.css и stylesheet-dark.css оболочки HypeDE."""

from pathlib import Path
import re
import sys

ROOT = Path(__file__).resolve().parent.parent
TEMPLATE = ROOT / "shell/theme/stylesheet.css.in"
OUT_DIR = ROOT / "shell/extension/hypede-shell@hypede.dev"

ACCENT = "-st-accent-color"

ON = {
    "tile_on": f"st-mix({ACCENT}, #ffffff, 42%)",
    "tile_on_hover": f"st-mix({ACCENT}, #ffffff, 36%)",
    "tile_on_fg": f"st-mix({ACCENT}, #000000, 25%)",
}

PALETTES = {
    "dark": ON | {
        "fg": "#e3e3e3",
        "dim": "#c4c7c5",
        "shelf_bg": "rgba(46, 49, 55, 0.80)",
        "shelf_bg_overview": "rgba(46, 49, 55, 0.45)",
        "hover": "rgba(255, 255, 255, 0.08)",
        "pressed": "rgba(255, 255, 255, 0.14)",
        "dot": "rgba(227, 227, 227, 0.55)",
        "tray_bg": "rgba(255, 255, 255, 0.10)",
        "tray_hover": "rgba(255, 255, 255, 0.16)",
        "tooltip_bg": "rgba(227, 227, 227, 0.96)",
        "tooltip_fg": "#1f1f1f",
        "bubble_bg": "rgba(46, 49, 55, 0.96)",
        "fullscreen_bg": "rgba(18, 19, 21, 0.62)",
        "overview_shade": "rgba(0, 0, 0, 0.34)",
        "bubble_border": "rgba(255, 255, 255, 0.08)",
        "bubble_shadow": "0 6px 24px rgba(0, 0, 0, 0.34)",
        "small_shadow": "0 2px 12px rgba(0, 0, 0, 0.30)",
        "submenu_bg": "rgba(255, 255, 255, 0.06)",
        "separator": "rgba(255, 255, 255, 0.10)",
        "search_bg": "rgba(255, 255, 255, 0.08)",
        "chip_bg": "rgba(255, 255, 255, 0.08)",
        "chip_hover": "rgba(255, 255, 255, 0.14)",
        "tile_off": "rgba(255, 255, 255, 0.10)",
        "tile_off_hover": "rgba(255, 255, 255, 0.16)",
        "snap_zone": "rgba(255, 255, 255, 0.16)",
        "shelf_solid": "#000000",
        "plate_shadow": "rgba(0, 0, 0, 0.45)",
        "slider_track": "rgba(255, 255, 255, 0.14)",
        "bar_track": "rgba(255, 255, 255, 0.14)",
        "scrollbar": "rgba(255, 255, 255, 0.24)",
        "focus_ring": f"st-mix({ACCENT}, #ffffff, 55%)",
        "accent_fg_on_surface": f"st-mix({ACCENT}, #ffffff, 45%)",
    },
    "light": ON | {
        "fg": "#1f1f1f",
        "dim": "#444746",
        "shelf_bg": "rgba(226, 234, 246, 0.80)",
        "shelf_bg_overview": "rgba(226, 234, 246, 0.50)",
        "hover": "rgba(31, 31, 31, 0.06)",
        "pressed": "rgba(31, 31, 31, 0.12)",
        "dot": "rgba(31, 31, 31, 0.45)",
        "tray_bg": "rgba(255, 255, 255, 0.60)",
        "tray_hover": "rgba(255, 255, 255, 0.85)",
        "tooltip_bg": "rgba(48, 49, 52, 0.96)",
        "tooltip_fg": "#f1f1f1",
        "bubble_bg": "rgba(226, 234, 246, 0.96)",
        "fullscreen_bg": "rgba(236, 240, 246, 0.62)",
        "overview_shade": "rgba(0, 0, 0, 0.10)",
        "bubble_border": "rgba(255, 255, 255, 0.50)",
        "bubble_shadow": "0 6px 24px rgba(0, 0, 0, 0.16)",
        "small_shadow": "0 2px 12px rgba(0, 0, 0, 0.14)",
        "submenu_bg": "rgba(31, 31, 31, 0.04)",
        "separator": "rgba(31, 31, 31, 0.10)",
        "search_bg": "rgba(255, 255, 255, 0.60)",
        "chip_bg": "rgba(255, 255, 255, 0.60)",
        "chip_hover": "rgba(255, 255, 255, 0.90)",
        "tile_off": "rgba(255, 255, 255, 0.60)",
        "tile_off_hover": "rgba(255, 255, 255, 0.90)",
        "snap_zone": "rgba(31, 31, 31, 0.12)",
        "shelf_solid": "#e1e3e1",
        "plate_shadow": "rgba(0, 0, 0, 0.22)",
        "slider_track": "rgba(255, 255, 255, 0.60)",
        "bar_track": "rgba(31, 31, 31, 0.10)",
        "scrollbar": "rgba(31, 31, 31, 0.22)",
        "focus_ring": f"st-mix({ACCENT}, #000000, 80%)",
        "accent_fg_on_surface": f"st-mix({ACCENT}, #000000, 80%)",
    },
}


def render(template: str, palette: dict) -> str:
    def substitute(match: re.Match) -> str:
        name = match.group(1)
        if name not in palette:
            sys.exit(f"gen-shell-css: в палитре нет цвета «{name}»")
        return palette[name]

    return re.sub(r"@([a-z_]+)@", substitute, template)


def main() -> None:
    template = TEMPLATE.read_text(encoding="utf-8")
    header = "/* Сгенерировано tools/gen-shell-css.py из shell/theme/stylesheet.css.in — не править вручную. */\n"
    for variant, palette in PALETTES.items():
        out = OUT_DIR / f"stylesheet-{variant}.css"
        out.write_text(header + render(template, palette), encoding="utf-8")
        print(f"записан {out.relative_to(ROOT)}")


if __name__ == "__main__":
    main()
