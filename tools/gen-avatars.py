#!/usr/bin/env python3
"""Рисует готовые аватары HypeDE для «Настроек» (Персонализация → Фото).

Как у Chrome OS: светлый пастельный фон, на нём крупная картинка
насыщенного цвета того же тона. Картинки — Material Symbols (Rounded,
закрашенные; Apache 2.0), те же, что в теме значков HypeDE. Аватар
квадратный, а показывается кругом, поэтому картинка стоит в центре.

    curl -sSLo ms.tgz https://registry.npmjs.org/@material-symbols/svg-400/-/svg-400-0.47.5.tgz
    tar xzf ms.tgz
    python3 tools/gen-avatars.py package/rounded

Результат лежит в репозитории (data/avatars), для сборки пакета скрипт
запускать не нужно.
"""

from pathlib import Path
import re
import sys

ROOT = Path(__file__).resolve().parent.parent
OUT = ROOT / "data/avatars"

# Тона палитры Material You
TONES = {
    "blue": ("#d3e3fd", "#0b57d0"),
    "green": ("#c4eed0", "#146c2e"),
    "yellow": ("#ffe8a3", "#795900"),
    "red": ("#ffdad6", "#b3261e"),
    "purple": ("#e9ddff", "#6750a4"),
    "teal": ("#bfefea", "#006a63"),
    "orange": ("#ffdcc2", "#8f4c00"),
    "pink": ("#ffd8ec", "#8e2e64"),
}

# Имя файла →
AVATARS = [
    ("cat", "pets", "orange"),
    ("rocket", "rocket_launch", "blue"),
    ("leaf", "eco", "green"),
    ("boat", "sailing", "teal"),
    ("coffee", "coffee", "orange"),
    ("music", "music_note", "purple"),
    ("palette", "palette", "pink"),
    ("game", "sports_esports", "blue"),
    ("mountains", "landscape", "teal"),
    ("bird", "flutter_dash", "yellow"),
    ("rabbit", "cruelty_free", "pink"),
    ("bee", "emoji_nature", "yellow"),
    ("flower", "local_florist", "red"),
    ("moon", "bedtime", "purple"),
    ("sun", "sunny", "yellow"),
    ("ice-cream", "icecream", "red"),
    ("headphones", "headphones", "green"),
    ("skateboard", "skateboarding", "red"),
    ("forest", "forest", "green"),
    ("owl", "owl", "purple"),
]

SIZE = 512
GLYPH = 288


def glyph_paths(svg):
    """Пути значка и его viewBox."""
    box = re.search(r'viewBox="([^"]+)"', svg).group(1)
    paths = re.findall(r'<path d="([^"]+)"', svg)
    return box, paths


def avatar(box, paths, bg, fg):
    x, y, w, h = (float(v) for v in box.split())
    scale = GLYPH / max(w, h)
    offset = (SIZE - GLYPH) / 2
    body = "".join(f'<path d="{d}"/>' for d in paths)
    return (
        f'<svg xmlns="http://www.w3.org/2000/svg" width="{SIZE}" height="{SIZE}" viewBox="0 0 {SIZE} {SIZE}">'
        f'<rect width="{SIZE}" height="{SIZE}" fill="{bg}"/>'
        f'<circle cx="{SIZE * 0.5}" cy="{SIZE * 0.5}" r="{SIZE * 0.36}" fill="{fg}" fill-opacity="0.08"/>'
        f'<g fill="{fg}" transform="translate({offset} {offset}) scale({scale:.5f}) translate({-x} {-y})">{body}</g>'
        "</svg>\n"
    )


def main():
    if len(sys.argv) != 2:
        sys.exit(__doc__)
    source = Path(sys.argv[1])
    OUT.mkdir(parents=True, exist_ok=True)
    for old in OUT.glob("*.svg"):
        old.unlink()
    for n, (name, icon, tone) in enumerate(AVATARS, 1):
        box, paths = glyph_paths((source / f"{icon}-fill.svg").read_text())
        bg, fg = TONES[tone]
        (OUT / f"{n:02d}-{name}.svg").write_text(avatar(box, paths, bg, fg))
    print(f"{len(AVATARS)} аватаров в {OUT.relative_to(ROOT)}")


if __name__ == "__main__":
    main()
