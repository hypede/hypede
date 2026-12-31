#!/usr/bin/env python3
"""Рисует цветные значки программ HypeDE в стиле Chrome OS."""

from pathlib import Path
import math
import sys

ROOT = Path(__file__).resolve().parent.parent
HICOLOR = ROOT / "assets/icons/hicolor"
THEME = ROOT / "data/icons/HypeDE/apps"
SIZES = (16, 24, 32, 48, 64, 128, 256)

# Палитра Google / Material
BLUE, BLUE_D, BLUE_L = "#1a73e8", "#1557b0", "#4c8df6"
RED, YELLOW, GREEN = "#ea4335", "#fbbc04", "#34a853"
GREY, GREY_L = "#5f6368", "#e8eaed"


def grad(gid: str, top: str, bottom: str) -> str:
    """Градиент сверху вниз по кругу."""
    return (f'<linearGradient id="{gid}" x1="0" y1="8" x2="0" y2="120" gradientUnits="userSpaceOnUse">'
            f'<stop offset="0" stop-color="{top}"/><stop offset="1" stop-color="{bottom}"/></linearGradient>')


def icon(body: str, base: str = "#ffffff", defs: str = "") -> str:
    """Круг 112 с тенью и знаком внутри. base — цвет или url(#…)."""
    return f"""<svg xmlns="http://www.w3.org/2000/svg" width="128" height="128" viewBox="0 0 128 128">
<defs>
<radialGradient id="shadow" cx="64" cy="66" r="60" gradientUnits="userSpaceOnUse">
<stop offset="0.88" stop-color="#000" stop-opacity="0.25"/>
<stop offset="0.94" stop-color="#000" stop-opacity="0.08"/>
<stop offset="1" stop-color="#000" stop-opacity="0"/>
</radialGradient>
<linearGradient id="shade" x1="0" y1="8" x2="0" y2="120" gradientUnits="userSpaceOnUse">
<stop offset="0" stop-color="#fff" stop-opacity="0.10"/>
<stop offset="1" stop-color="#000" stop-opacity="0.06"/>
</linearGradient>
{defs}
</defs>
<circle cx="64" cy="66" r="60" fill="url(#shadow)"/>
<circle cx="64" cy="64" r="56" fill="{base}"/>
<circle cx="64" cy="64" r="56" fill="url(#shade)"/>
{body}
</svg>
"""


def gear(cx: float, cy: float, teeth: int, r_in: float, r_out: float, fill: str) -> str:
    """Шестерёнка: зубцы-трапеции со скруглёнными углами (обводка тем же цветом)."""
    pts = []
    step = 2 * math.pi / teeth
    for i in range(teeth):
        a = i * step - math.pi / 2
        for da, r in ((-0.30, r_in), (-0.17, r_out), (0.17, r_out), (0.30, r_in)):
            pts.append(f"{cx + r * math.cos(a + da * step * 1.6):.2f},{cy + r * math.sin(a + da * step * 1.6):.2f}")
    return (f'<polygon points="{" ".join(pts)}" fill="{fill}" stroke="{fill}" stroke-width="5" '
            f'stroke-linejoin="round"/>')


def folder(front: str, back: str, glyph: str = "") -> str:
    """Папка в стиле Material: задник с вкладкой и лицевая часть."""
    return (f'<path d="M36 38h16.5a6 6 0 0 1 4.6 2.2L61 45h31a6 6 0 0 1 6 6v31H30V44a6 6 0 0 1 6-6Z" fill="{back}"/>'
            f'<rect x="30" y="52" width="68" height="38" rx="7" fill="{front}"/>{glyph}')


# Свои программы
APPS = {}

APPS["dev.hypede.Files"] = icon(folder("url(#f)", BLUE_D), defs=grad("f", BLUE_L, BLUE))

APPS["dev.hypede.Settings"] = icon(
    gear(64, 64, 8, 26, 35, "url(#g)") + '<circle cx="64" cy="64" r="11" fill="#fff"/>',
    defs=grad("g", "#5e97f6", BLUE_D))

APPS["dev.hypede.Terminal"] = icon(
    '<path d="M40 49 55 64 40 79" fill="none" stroke="#81c995" stroke-width="9" '
    'stroke-linecap="round" stroke-linejoin="round"/>'
    '<path d="M66 81h22" stroke="#e8eaed" stroke-width="9" stroke-linecap="round"/>',
    base="url(#t)", defs=grad("t", "#4a4e54", "#202124"))

APPS["dev.hypede.Passwords"] = icon(
    '<g transform="rotate(-40 64 64)">'
    '<rect x="60" y="58" width="40" height="12" rx="6" fill="url(#k)"/>'
    '<rect x="82" y="62" width="9" height="18" rx="4.5" fill="url(#k)"/>'
    '<path d="M48 44a20 20 0 1 1 0 40 20 20 0 0 1 0-40Zm0 12a8 8 0 1 0 0 16 8 8 0 0 0 0-16Z" '
    'fill="url(#y)" fill-rule="evenodd"/></g>',
    defs=grad("k", BLUE_L, BLUE) + grad("y", "#fdd663", "#f9ab00"))

APPS["dev.hypede.Account"] = icon(
    '<circle cx="64" cy="51" r="14.5" fill="url(#u)"/>'
    '<path d="M37 87c0-12 12-19 27-19s27 7 27 19a5 5 0 0 1-5 5H42a5 5 0 0 1-5-5Z" fill="url(#u)"/>',
    defs=grad("u", BLUE_L, BLUE))

APPS["dev.hypede.Connect"] = icon(
    '<rect x="36" y="33" width="35" height="62" rx="9" fill="url(#d)"/>'
    '<rect x="41.5" y="41" width="24" height="42" rx="3.5" fill="#e8f0fe"/>'
    f'<path d="M80 53.5a16 16 0 0 1 0 21M88.5 45a28 28 0 0 1 0 38" fill="none" stroke="{GREEN}" '
    'stroke-width="6.5" stroke-linecap="round"/>',
    defs=grad("d", GREY, "#3c4043"))

APPS["dev.hypede.School"] = icon(
    '<path d="M64 44c-9-6-22-7-34-4v46c12-3 25-2 34 4Z" fill="url(#l)"/>'
    '<path d="M64 44c9-6 22-7 34-4v46c-12-3-25-2-34 4Z" fill="url(#r)"/>'
    '<path d="M77 39h10v22l-5-4-5 4Z" fill="' + RED + '"/>',
    defs=grad("l", BLUE_L, BLUE) + grad("r", "#8ab4f8", "#669df6"))

APPS["dev.hypede.ThemeStudio"] = icon(
    '<g transform="rotate(-18 64 70)"><rect x="40" y="34" width="26" height="56" rx="9" fill="url(#c1)"/></g>'
    '<g transform="rotate(4 64 70)"><rect x="51" y="32" width="26" height="56" rx="9" fill="url(#c2)"/></g>'
    '<g transform="rotate(24 64 70)"><rect x="62" y="34" width="26" height="56" rx="9" fill="url(#c3)"/>'
    '<circle cx="75" cy="78" r="5" fill="#ffffff" opacity="0.9"/></g>',
    base="url(#b)", defs=grad("b", "#b9a3ff", "#7c4dff") + grad("c1", "#fdd663", "#f9ab00")
    + grad("c2", "#f28b82", "#ea4335") + grad("c3", "#8ab4f8", BLUE))

APPS["dev.hypede.TaskManager"] = icon(
    f'<rect x="35" y="64" width="15" height="25" rx="7.5" fill="{GREEN}"/>'
    f'<rect x="56.5" y="50" width="15" height="39" rx="7.5" fill="{YELLOW}"/>'
    f'<rect x="78" y="38" width="15" height="51" rx="7.5" fill="{BLUE}"/>')

APPS["dev.hypede.Tweaks"] = icon(
    '<path d="M64 33c-17 0-31 13.4-31 30.4C33 80 46.5 95 63 95c4.2 0 6.5-2.6 6.5-6 0-1.7-.7-3-1.6-4.2'
    '-.9-1.1-1.5-2.3-1.5-3.8 0-3.2 2.6-5.6 5.8-5.6H79c9.3 0 16-6.9 16-15.6C95 45 81.2 33 64 33Z" '
    'fill="url(#p)"/>'
    f'<circle cx="47" cy="64" r="6" fill="{RED}"/><circle cx="54" cy="48" r="6" fill="{YELLOW}"/>'
    f'<circle cx="72" cy="45" r="6" fill="{GREEN}"/><circle cx="84" cy="58" r="6" fill="{BLUE}"/>',
    base="url(#b)", defs=grad("b", "#d3e3fd", "#a8c7fa") + grad("p", "#ffffff", "#f1f3f4"))

APPS["dev.hypede.Weather"] = icon(
    '<circle cx="76" cy="50" r="17" fill="url(#s)"/>'
    '<g fill="#000" opacity="0.10" transform="translate(0 2)">'
    '<circle cx="53" cy="71" r="14"/><circle cx="69" cy="65" r="17"/><circle cx="84" cy="74" r="11"/>'
    '<rect x="39" y="71" width="56" height="14" rx="7"/></g>'
    '<g fill="#fff"><circle cx="53" cy="71" r="14"/><circle cx="69" cy="65" r="17"/>'
    '<circle cx="84" cy="74" r="11"/><rect x="39" y="71" width="56" height="14" rx="7"/></g>',
    base="url(#sky)", defs=grad("sky", "#8ab4f8", BLUE) + grad("s", "#fde293", "#f9ab00"))

# Тур и знак HypeDE
MARK = ('<rect x="36.3" y="36.3" width="18.5" height="55.4" rx="5.9" fill="#fff"/>'
        '<rect x="73.2" y="36.3" width="18.5" height="55.4" rx="5.9" fill="#fff" opacity="0.82"/>'
        '<rect x="50.6" y="57.3" width="26.9" height="13.4" rx="5" fill="#fff"/>')
APPS["dev.hypede.Welcome"] = icon(MARK, base="url(#w)", defs=grad("w", "#5e97f6", BLUE_D))
# Знак системы — тот же круг
APPS["hypede"] = APPS["dev.hypede.Welcome"]

APPS["dev.hypede.Assistant"] = icon(
    '<path d="M60 30c1.6 17 11 26.4 28 28-17 1.6-26.4 11-28 28-1.6-17-11-26.4-28-28 17-1.6 26.4-11 28-28Z" '
    'fill="url(#a)" transform="translate(2 6)"/>'
    '<path d="M86 30c.7 6.4 4.1 9.8 10.5 10.5C90.1 41.2 86.7 44.6 86 51c-.7-6.4-4.1-9.8-10.5-10.5'
    'C81.9 39.8 85.3 36.4 86 30Z" fill="url(#a)"/>',
    defs='<linearGradient id="a" x1="34" y1="34" x2="96" y2="92" gradientUnits="userSpaceOnUse">'
         '<stop offset="0" stop-color="#4285f4"/><stop offset="0.55" stop-color="#9b72cb"/>'
         '<stop offset="1" stop-color="#d96570"/></linearGradient>')

APPS["dev.hypede.Installer"] = icon(
    '<path d="M64 34v36M48 56l16 16 16-16" fill="none" stroke="url(#i)" stroke-width="11" '
    'stroke-linecap="round" stroke-linejoin="round"/>'
    f'<rect x="36" y="84" width="56" height="10" rx="5" fill="{GREEN}"/>',
    defs=grad("i", BLUE_L, BLUE))

APPS["dev.hypede.TypoFix"] = icon(
    '<path d="M38 42h36M56 42v44" stroke="url(#c)" stroke-width="11" stroke-linecap="round"/>'
    f'<path d="M66 74l8 8 16-18" fill="none" stroke="{GREEN}" stroke-width="9" '
    'stroke-linecap="round" stroke-linejoin="round"/>',
    defs=grad("c", BLUE_L, BLUE))


# Частые программы GNOME и места
GNOME = {}

GNOME["org.gnome.Nautilus"] = APPS["dev.hypede.Files"]
GNOME["user-home"] = icon(folder("url(#f)", BLUE_D,
                                 '<path d="M64 60 52 70v12h8v-7h8v7h8V70Z" fill="#fff"/>'),
                          defs=grad("f", BLUE_L, BLUE))
# Папки в «Файлах» рисуются сеткой, поэтому без круга
BARE_FOLDER = ('<svg xmlns="http://www.w3.org/2000/svg" width="128" height="128" viewBox="0 0 128 128">'
               f'<defs>{grad("f", BLUE_L, BLUE)}</defs>'
               f'<g transform="translate(-38 -40) scale(1.6)">{folder("url(#f)", BLUE_D)}</g></svg>\n')
for name in ("folder", "inode-directory"):
    GNOME[name] = BARE_FOLDER

TRASH = ('<path d="M44 46h40" stroke="{lid}" stroke-width="7" stroke-linecap="round"/>'
         '<path d="M57 41h14" stroke="{lid}" stroke-width="6" stroke-linecap="round"/>'
         '<path d="M47 52h34l-3 34a6 6 0 0 1-6 5.5H56a6 6 0 0 1-6-5.5Z" fill="url(#c)"/>'
         '{inside}')
GNOME["user-trash"] = icon(TRASH.format(lid=GREY, inside=""), defs=grad("c", "#80868b", GREY))
GNOME["user-trash-full"] = icon(TRASH.format(
    lid=GREY, inside='<path d="M58 60v22M70 60v22" stroke="#fff" stroke-opacity=".7" stroke-width="4" '
                     'stroke-linecap="round"/>'), defs=grad("c", "#80868b", GREY))

GNOME["org.gnome.Calculator"] = icon(
    '<rect x="38" y="36" width="52" height="56" rx="10" fill="url(#c)"/>'
    '<rect x="45" y="43" width="38" height="12" rx="4" fill="#e8f0fe"/>'
    + "".join(f'<circle cx="{50 + 14 * c}" cy="{65 + 12 * r}" r="4" fill="#fff"/>'
              for r in range(2) for c in range(3) if (r, c) != (1, 2))
    + f'<circle cx="78" cy="77" r="5" fill="{YELLOW}"/>',
    defs=grad("c", "#5f6368", "#3c4043"))

PAGE = ('<path d="M44 34h28l14 14v40a6 6 0 0 1-6 6H44a6 6 0 0 1-6-6V40a6 6 0 0 1 6-6Z" fill="url(#pg)"/>'
        '<path d="M72 34v10a4 4 0 0 0 4 4h10Z" fill="{fold}"/>')
GNOME["org.gnome.TextEditor"] = icon(
    PAGE.format(fold="#c6dafc")
    + ''.join(f'<rect x="46" y="{56 + 9 * i}" width="{w}" height="4.5" rx="2.25" fill="{BLUE}"/>'
              for i, w in enumerate((30, 24, 30, 16))),
    base="url(#b)", defs=grad("pg", "#ffffff", "#f1f3f4") + grad("b", "#d3e3fd", "#a8c7fa"))

GNOME["org.gnome.Loupe"] = icon(
    '<rect x="34" y="40" width="60" height="48" rx="9" fill="url(#sky)"/>'
    f'<circle cx="78" cy="54" r="6" fill="{YELLOW}"/>'
    f'<path d="M34 76l16-16 13 13 8-7 23 20v1a9 9 0 0 1-9 9H43a9 9 0 0 1-9-9Z" fill="{GREEN}"/>',
    defs=grad("sky", "#8ab4f8", BLUE))

GNOME["org.gnome.Papers"] = icon(
    PAGE.format(fold="#f6aea9")
    + f'<rect x="46" y="58" width="32" height="14" rx="4" fill="{RED}"/>'
    + '<path d="M50 68v-6h3a2 2 0 0 1 0 4h-3M58 62v6h2a3 3 0 0 0 0-6Zm9 0h4m-4 0v6m0-3h3" '
      'fill="none" stroke="#fff" stroke-width="1.6" stroke-linecap="round" stroke-linejoin="round"/>'
    + f'<rect x="46" y="78" width="32" height="4.5" rx="2.25" fill="{GREY_L}"/>',
    base="url(#b)", defs=grad("pg", "#ffffff", "#f1f3f4") + grad("b", "#fce8e6", "#f6aea9"))


def render(svg_path: Path, name: str, svg: str, folder: Path) -> None:
    try:
        import cairosvg
    except ImportError:
        return
    for size in SIZES:
        out = folder / f"{size}x{size}/apps/{name}.png"
        out.parent.mkdir(parents=True, exist_ok=True)
        cairosvg.svg2png(bytestring=svg.encode(), write_to=str(out), output_width=size, output_height=size)


def main() -> int:
    scalable = HICOLOR / "scalable/apps"
    scalable.mkdir(parents=True, exist_ok=True)
    for name, svg in APPS.items():
        (scalable / f"{name}.svg").write_text(svg)
        render(scalable, name, svg, HICOLOR)
    THEME.mkdir(parents=True, exist_ok=True)
    for old in THEME.glob("*.svg"):
        old.unlink()
    for name, svg in GNOME.items():
        (THEME / f"{name}.svg").write_text(svg)
    print(f"значков программ: {len(APPS)} → {HICOLOR.relative_to(ROOT)}, "
          f"в теме: {len(GNOME)} → {THEME.relative_to(ROOT)}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
