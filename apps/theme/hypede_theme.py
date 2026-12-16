"""Темы HypeDE."""

import base64
import contextlib
import hashlib
import json
import os
import re
import sys
import time
from pathlib import Path

FORMAT = 2
SHELL = "dev.hypede.shell"
IFACE = "org.gnome.desktop.interface"
BG = "org.gnome.desktop.background"

# Группа в файле → [ 
TABLE = {
    "colors": [
        ("scheme", IFACE, "color-scheme"),
        ("accent", SHELL, "accent-custom"),
        ("gnome-accent", IFACE, "accent-color"),
        ("shelf", SHELL, "shelf-color"),
        ("menus", SHELL, "launcher-color"),
    ],
    "wallpaper": [
        ("light", BG, "picture-uri"),
        ("dark", BG, "picture-uri-dark"),
        ("fit", BG, "picture-options"),
        ("color", BG, "primary-color"),
        ("live", SHELL, "wallpaper-live"),
        ("live-speed", SHELL, "wallpaper-live-speed"),
    ],
    "shelf": [
        ("position", SHELL, "shelf-position"),
        ("alignment", SHELL, "shelf-alignment"),
        ("style", SHELL, "shelf-style"),
        ("size", SHELL, "shelf-size"),
        ("icon-size", SHELL, "shelf-icon-size"),
        ("opacity", SHELL, "shelf-opacity"),
        ("blur", SHELL, "shelf-blur"),
        ("indicator", SHELL, "shelf-running-indicator"),
        ("hover-zoom", SHELL, "shelf-hover-zoom"),
        ("show-date", SHELL, "show-date"),
    ],
    "launcher": [
        ("style", SHELL, "launcher-style"),
        ("columns", SHELL, "launcher-columns"),
        ("icon-size", SHELL, "launcher-icon-size"),
        ("labels", SHELL, "launcher-show-labels"),
        ("opacity", SHELL, "launcher-opacity"),
        ("blur", SHELL, "launcher-blur"),
    ],
    "desktop": [
        ("icons", SHELL, "desktop-icons"),
        ("icon-size", SHELL, "desktop-icon-size"),
        ("show-home", SHELL, "desktop-show-home"),
        ("show-trash", SHELL, "desktop-show-trash"),
    ],
    "windows": [
        ("corner-radius", SHELL, "corner-radius"),
        ("rounded-windows", SHELL, "window-corners"),
        ("window-radius", SHELL, "window-corner-radius"),
        ("animations", SHELL, "window-animations"),
        ("animation-speed", SHELL, "animation-speed"),
        ("genie", SHELL, "minimize-genie"),
        ("jelly", SHELL, "window-wobbly"),
        ("buttons", "org.gnome.desktop.wm.preferences", "button-layout"),
        ("notifications", SHELL, "notification-position"),
        ("greeting", SHELL, "greeting"),
    ],
    "lockscreen": [
        ("style", SHELL, "lock-style"),
        ("clock", SHELL, "lock-clock-style"),
        ("clock-color", SHELL, "lock-clock-color"),
        ("clock-size", SHELL, "lock-clock-size"),
        ("message", SHELL, "lock-message"),
        ("wallpaper", SHELL, "lock-wallpaper"),
        ("blur", SHELL, "lock-blur"),
        ("dim", SHELL, "lock-dim"),
        ("waves", SHELL, "lock-intro-animation"),
        ("cards", SHELL, "lock-show-cards"),
    ],
    "fonts": [
        ("interface", IFACE, "font-name"),
        ("documents", IFACE, "document-font-name"),
        ("monospace", IFACE, "monospace-font-name"),
    ],
    "icons": [
        ("theme", IFACE, "icon-theme"),
        ("cursor", IFACE, "cursor-theme"),
        ("cursor-size", IFACE, "cursor-size"),
    ],
    "sounds": [
        ("theme", "org.gnome.desktop.sound", "theme-name"),
    ],
}

# Ключи-адреса картинок и видео
MEDIA_KEYS = {("wallpaper", "light"), ("wallpaper", "dark"), ("wallpaper", "live"),
              ("lockscreen", "wallpaper")}
MEDIA_EXT = {".png", ".jpg", ".jpeg", ".webp", ".svg", ".gif", ".mp4", ".webm", ".mkv", ".mov"}
RESET_IF_MISSING = [("colors", "accent"), ("colors", "shelf"), ("colors", "menus"),
                    ("wallpaper", "live"), ("windows", "genie"), ("windows", "jelly"),
                    ("lockscreen", "clock-color"), ("lockscreen", "wallpaper"), ("lockscreen", "message")]
MAX_EMBED = 64 * 1024 * 1024
COLOR_KEYS = {"accent-custom", "shelf-color", "launcher-color", "lock-clock-color"}
HEX = re.compile(r"^#[0-9a-fA-F]{6}$")

# Пакет темы: звуки, значки и CSS оболочки
SOUND_NAME = re.compile(r"^[a-z0-9][a-z0-9-]{0,60}\.(oga|ogg|wav)$")
ICON_NAME = re.compile(r"^(apps|places|mimetypes|status|devices|actions|categories|emblems)/[A-Za-z0-9][A-Za-z0-9._-]{0,120}\.(svg|png)$")
MAX_SOUND = 4 * 1024 * 1024
MAX_PACK_FILES = 3000
MAX_CSS = 256 * 1024


def _data_home():
    return Path(os.environ.get("XDG_DATA_HOME") or Path.home() / ".local/share")


USER_DIR = _data_home() / "hypede/themes"
# Ключи, которые задала последняя тема
APPLIED = _data_home() / "hypede/theme-applied.json"


def system_dirs():
    dirs = os.environ.get("XDG_DATA_DIRS") or "/usr/local/share:/usr/share"
    seen = []
    for d in dirs.split(":"):
        p = Path(d) / "hypede/themes"
        if d and p not in seen:
            seen.append(p)
    return seen


def _gio():
    import gi
    gi.require_version("Gio", "2.0")
    from gi.repository import Gio, GLib
    return Gio, GLib


_settings_cache = {}


def _settings(schema_id):
    """GSettings схемы или None, если схемы нет."""
    if schema_id not in _settings_cache:
        Gio, _ = _gio()
        source = Gio.SettingsSchemaSource.get_default()
        schema = source.lookup(schema_id, True) if source else None
        _settings_cache[schema_id] = (Gio.Settings.new(schema_id), schema) if schema else (None, None)
    return _settings_cache[schema_id]


def slug(name):
    s = re.sub(r"[^\w-]+", "-", name.strip().lower(), flags=re.UNICODE).strip("-")
    return s or "theme"


# Чтение текущего вида

def _to_json(variant):
    t = variant.get_type_string()
    if t in ("s", "b", "i", "u", "d"):
        return variant.unpack()
    if t == "as":
        return list(variant.unpack())
    return None


def current(name="", author=""):
    theme = {"hypede-theme": FORMAT, "name": name, "author": author}
    for group, rows in TABLE.items():
        out = {}
        for field, schema_id, key in rows:
            settings, schema = _settings(schema_id)
            if not settings or not schema.has_key(key):
                continue
            value = _to_json(settings.get_value(key))
            if value is not None:
                out[field] = value
        if out:
            theme[group] = out
    return theme


# Проверка и применение

class ThemeError(Exception):
    pass


def _variant_for(schema, key, value):
    """JSON-значение → GLib.Variant нужного типа, с проверкой диапазона."""
    _, GLib = _gio()
    k = schema.get_key(key)
    t = k.get_value_type().dup_string()
    try:
        if t == "s":
            if not isinstance(value, str) or len(value) > 4096:
                return None
            if key in COLOR_KEYS and value and not HEX.match(value):
                return None
            variant = GLib.Variant("s", value)
        elif t == "b":
            if not isinstance(value, bool):
                return None
            variant = GLib.Variant("b", value)
        elif t in ("i", "u"):
            if isinstance(value, bool) or not isinstance(value, (int, float)):
                return None
            variant = GLib.Variant(t, int(value))
        elif t == "d":
            if isinstance(value, bool) or not isinstance(value, (int, float)):
                return None
            variant = GLib.Variant("d", float(value))
        else:
            return None
    except (TypeError, OverflowError, ValueError):
        return None
    return variant if k.range_check(variant) else None


def _safe_uri(value, strict=False):
    """Обои — только локальные файлы, ресурсы GNOME и встроенные живые обои."""
    if value == "" or value.startswith("resource:///") or re.fullmatch(r"hypede:[a-z-]+", value):
        return True
    if not value.startswith("file:///"):
        return False
    from urllib.parse import unquote
    path = Path(unquote(value[7:]))
    if ".." in path.parts:
        return False
    roots = [Path(d) for d in (os.environ.get("XDG_DATA_DIRS") or "/usr/local/share:/usr/share").split(":") if d]
    roots += [Path("/usr/share"), USER_DIR]
    try:
        real = path.resolve()
    except OSError:
        return False
    if any(real.is_relative_to(r.resolve()) for r in roots):
        return True
    if strict:
        return False
    home = Path.home().resolve()
    return real.is_relative_to(home) and not any(p.startswith(".") for p in real.relative_to(home).parts[:-1])


def load(path):
    path = Path(path)
    try:
        return parse(path.read_text(encoding="utf-8"), path.name)
    except (OSError, UnicodeDecodeError) as e:
        raise ThemeError(f"{path.name}: не JSON-файл темы ({e})")


def parse(text, name):
    path = Path(name)
    try:
        data = json.loads(text)
    except json.JSONDecodeError as e:
        raise ThemeError(f"{path.name}: не JSON-файл темы ({e})")
    if not isinstance(data, dict) or "hypede-theme" not in data:
        raise ThemeError(f"{path.name}: это не тема HypeDE")
    if not isinstance(data.get("hypede-theme"), int) or data["hypede-theme"] > FORMAT:
        raise ThemeError(f"{path.name}: тема для более новой версии HypeDE")
    return data


# Проверка файлов из чужих тем

MAGIC = {
    ".png": [(0, b"\x89PNG\r\n\x1a\n")],
    ".jpg": [(0, b"\xff\xd8\xff")],
    ".jpeg": [(0, b"\xff\xd8\xff")],
    ".gif": [(0, b"GIF87a"), (0, b"GIF89a")],
    ".webp": [(8, b"WEBP")],
    ".mp4": [(4, b"ftyp")],
    ".mov": [(4, b"ftyp"), (4, b"moov"), (4, b"wide"), (4, b"mdat")],
    ".webm": [(0, b"\x1a\x45\xdf\xa3")],
    ".mkv": [(0, b"\x1a\x45\xdf\xa3")],
}
PIXBUF_FORMAT = {".png": "png", ".jpg": "jpeg", ".jpeg": "jpeg", ".gif": "gif", ".webp": "webp"}
MAX_PIXELS = 64_000_000
MAX_SVG = 8 * 1024 * 1024

# Отдельный процесс
_REBUILD = r"""
import resource, sys
resource.setrlimit(resource.RLIMIT_AS, (1 << 30, 1 << 30))
resource.setrlimit(resource.RLIMIT_CPU, (20, 20))
import gi
gi.require_version("GdkPixbuf", "2.0")
from gi.repository import GdkPixbuf
src, dst, fmt, max_side = sys.argv[1], sys.argv[2], sys.argv[3], int(sys.argv[4])
info, w, h = GdkPixbuf.Pixbuf.get_file_info(src)
if info and (info.get_name() != fmt or w * h > %d):
    sys.exit(3)
if fmt == "gif":
    anim = GdkPixbuf.PixbufAnimation.new_from_file(src)
    sys.exit(0 if anim.get_width() * anim.get_height() <= %d else 3)
pb = GdkPixbuf.Pixbuf.new_from_file(src)
w, h = pb.get_width(), pb.get_height()
if w <= 0 or h <= 0 or w * h > %d:
    sys.exit(3)
if max_side and max(w, h) > max_side:
    k = max_side / max(w, h)
    pb = pb.scale_simple(max(1, int(w * k)), max(1, int(h * k)), GdkPixbuf.InterpType.BILINEAR)
if fmt == "jpeg":
    pb.savev(dst, "jpeg", ["quality"], ["92"])
else:
    pb.savev(dst, "png", [], [])
""" % (MAX_PIXELS, MAX_PIXELS, MAX_PIXELS)


def _limited(argv, timeout=30):
    import subprocess
    env = dict(os.environ)
    env["XDG_DATA_DIRS"] = ":".join(filter(None, [env.get("XDG_DATA_DIRS"), "/usr/local/share", "/usr/share"]))
    try:
        return subprocess.run(argv, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
                              timeout=timeout, env=env).returncode
    except (OSError, subprocess.TimeoutExpired):
        return -1


def _have_pixbuf():
    try:
        import gi
        gi.require_version("GdkPixbuf", "2.0")
        from gi.repository import GdkPixbuf  # noqa: F401
        return True
    except (ImportError, ValueError):
        return False


def _check_svg(raw):
    import xml.etree.ElementTree as ET
    if len(raw) > MAX_SVG:
        raise ThemeError("SVG слишком большой")
    text = raw.decode("utf-8", "strict")
    if re.search(r"<!DOCTYPE|<!ENTITY|<\?xml-stylesheet", text, re.I):
        raise ThemeError("SVG с DOCTYPE или сущностями")
    root = ET.fromstring(text)
    if root.tag.rsplit("}", 1)[-1] != "svg":
        raise ThemeError("это не SVG")
    bad_tags = {"script", "foreignobject", "iframe", "embed", "object", "audio", "video", "image", "use"}
    for el in root.iter():
        tag = el.tag.rsplit("}", 1)[-1].lower()
        if tag in bad_tags and not (tag == "use" and all(
                v.startswith("#") for k, v in el.attrib.items() if k.rsplit("}", 1)[-1] == "href")):
            raise ThemeError(f"в SVG запрещённый элемент <{tag}>")
        for k, v in el.attrib.items():
            name = k.rsplit("}", 1)[-1].lower()
            if name.startswith("on"):
                raise ThemeError("в SVG обработчик событий")
            if name == "href" and not v.startswith("#"):
                raise ThemeError("в SVG внешняя ссылка")
            if re.search(r"url\(\s*['\"]?(?!#)", v, re.I) or "javascript:" in v.lower():
                raise ThemeError("в SVG внешний адрес")
        if tag == "style" and re.search(r"@import|url\(\s*['\"]?(?!#)", el.text or "", re.I):
            raise ThemeError("в SVG внешний стиль")
    return raw


def _clamscan(path):
    import shutil
    scanner = shutil.which("clamdscan") or shutil.which("clamscan")
    if scanner and _limited([scanner, "--no-summary", str(path)], timeout=120) == 1:
        raise ThemeError("антивирус ClamAV нашёл угрозу")


def check_media(name, raw, max_side=0):
    """Проверить и пересобрать файл темы. Возвращает (имя, байты) или ThemeError."""
    import shutil
    import tempfile
    ext = Path(name).suffix.lower()
    if ext not in MEDIA_EXT:
        raise ThemeError(f"{name}: такие файлы в темах не разрешены")
    if ext == ".svg":
        return name, _check_svg(raw)
    if not any(raw[off:off + len(sig)] == sig for off, sig in MAGIC[ext]):
        raise ThemeError(f"{name}: содержимое не совпадает с расширением {ext}")
    if ext == ".webp" and raw[:4] != b"RIFF":
        raise ThemeError(f"{name}: повреждённый WebP")
    with tempfile.TemporaryDirectory() as d:
        src = Path(d) / ("in" + ext)
        src.write_bytes(raw)
        _clamscan(src)
        if ext in PIXBUF_FORMAT:
            if not _have_pixbuf():
                return name, raw
            fmt = PIXBUF_FORMAT[ext]
            out_ext = ".gif" if fmt == "gif" else (".jpg" if fmt == "jpeg" else ".png")
            dst = Path(d) / ("out" + out_ext)
            code = _limited([sys.executable, "-I", "-c", _REBUILD, str(src), str(dst), fmt, str(max_side)])
            if code != 0:
                raise ThemeError(f"{name}: картинка не прошла проверку")
            if fmt == "gif":
                return name, raw
            return str(Path(name).with_suffix(out_ext)), dst.read_bytes()
        discoverer = shutil.which("gst-discoverer-1.0")
        if discoverer and _limited([discoverer, "-t", "15", src.as_uri()], timeout=30) != 0:
            raise ThemeError(f"{name}: видео не прошло проверку")
    return name, raw


def check_sound(name, raw):
    """Звук из темы: Ogg или WAV, не больше 4 МБ."""
    if len(raw) > MAX_SOUND:
        raise ThemeError(f"{name}: звук больше {MAX_SOUND >> 20} МБ")
    ogg = raw[:4] == b"OggS"
    wav = raw[:4] == b"RIFF" and raw[8:12] == b"WAVE"
    if not (ogg if name.endswith((".oga", ".ogg")) else wav):
        raise ThemeError(f"{name}: это не звук {Path(name).suffix}")
    import shutil
    import tempfile
    with tempfile.TemporaryDirectory() as d:
        src = Path(d) / ("in" + Path(name).suffix)
        src.write_bytes(raw)
        _clamscan(src)
        discoverer = shutil.which("gst-discoverer-1.0")
        if discoverer and _limited([discoverer, "-t", "10", src.as_uri()], timeout=20) != 0:
            raise ThemeError(f"{name}: звук не прошёл проверку")
    return raw


def check_icon(name, raw):
    if name.endswith(".svg"):
        return _check_svg(raw)
    return check_media(Path(name).name, raw, max_side=512)[1]


def clean_css(text, files=None):
    """CSS оболочки: без @import, картинки — только свои."""
    if not isinstance(text, str) or len(text) > MAX_CSS:
        raise ThemeError(f"CSS темы больше {MAX_CSS >> 10} КБ")
    text = re.sub(r"@import[^;]*;?", "", text)

    def url(m):
        target = (files or {}).get(Path(m.group(1)[9:]).name) if m.group(1).startswith("embedded:") else None
        return f'url("{target}")' if target else "none"
    return re.sub(r"url\(\s*['\"]?([^'\")]*)['\"]?\s*\)", url, text)


def _entries(theme, key, pattern):
    """Файлы пакета key: {имя: base64} → [(имя, байты)]."""
    files = theme.get(key) or {}
    if not isinstance(files, dict):
        raise ThemeError(f"поле {key} должно быть объектом")
    if len(files) > MAX_PACK_FILES:
        raise ThemeError(f"в {key} больше {MAX_PACK_FILES} файлов")
    out = []
    for name, blob in files.items():
        name = str(name)
        if not pattern.match(name) or ".." in name:
            raise ThemeError(f"{key}: недопустимое имя {name}")
        try:
            out.append((name, base64.b64decode(blob, validate=True)))
        except (ValueError, TypeError):
            raise ThemeError(f"{name}: испорченный base64")
    return out


def _write_pack(theme, media_dir, check):
    """Звуки, значки и CSS из темы → готовые темы звуков и значков в каталоге темы."""
    name = str(theme.get("name") or media_dir.name)
    pack = dict(theme.get("pack") or {}) if isinstance(theme.get("pack"), dict) else {}
    sounds = _entries(theme, "sound-files", SOUND_NAME)
    if sounds:
        root = media_dir / "sound-theme"
        (root / "stereo").mkdir(parents=True, exist_ok=True)
        (root / "index.theme").write_text(
            f"[Sound Theme]\nName={name}\nInherits=hypede\nDirectories=stereo\n\n[stereo]\nOutputProfile=stereo\n",
            encoding="utf-8")
        for file, raw in sounds:
            (root / "stereo" / file).write_bytes(check_sound(file, raw) if check else raw)
        pack["sounds"] = True
    icons = _entries(theme, "icon-files", ICON_NAME)
    if icons:
        root = media_dir / "icon-theme"
        dirs = sorted({f"scalable/{file.split('/')[0]}" for file, _ in icons})
        base = str((theme.get("icons") or {}).get("theme") or "Adwaita")
        if base.startswith("hypede-"):
            base = "Adwaita"
        sections = "".join(f"\n[{d}]\nSize=48\nMinSize=8\nMaxSize=512\nType=Scalable\n" for d in dirs)
        root.mkdir(parents=True, exist_ok=True)
        (root / "index.theme").write_text(
            f"[Icon Theme]\nName={name}\nInherits={base},hicolor\nDirectories={','.join(dirs)}\n{sections}",
            encoding="utf-8")
        for file, raw in icons:
            target = root / "scalable" / file
            target.parent.mkdir(parents=True, exist_ok=True)
            target.write_bytes(check_icon(file, raw) if check else raw)
        pack["icons"] = True
        pack["icon-base"] = base
    if "shell-css" in theme:
        written = {p.name: p.resolve().as_uri() for p in media_dir.glob("*") if p.is_file()}
        media_dir.mkdir(parents=True, exist_ok=True)
        css = clean_css(theme["shell-css"], written)
        for old in media_dir.glob("shell-*.css"):
            old.unlink()
        # Новое содержимое — новое имя, иначе оболочка не заметит замену
        digest = hashlib.sha1(css.encode()).hexdigest()[:10]
        (media_dir / f"shell-{digest}.css").write_text(css, encoding="utf-8")
        pack["css"] = True
    for key in ("sound-files", "icon-files", "shell-css"):
        theme.pop(key, None)
    if pack:
        theme["pack"] = pack
    return theme


def unpack(theme, media_dir, check=True):
    """Все файлы темы — в её каталог."""
    return _write_pack(_extract_media(theme, media_dir, check), media_dir, check)


def _link(link, target):
    link.parent.mkdir(parents=True, exist_ok=True)
    if link.is_symlink() or link.is_file():
        link.unlink()
    elif link.is_dir():
        return
    link.symlink_to(target)


def activate_pack(theme, media_dir):
    """Подключить звуки, значки и CSS темы; без пакета — убрать CSS прошлой темы."""
    pack = theme.get("pack") or {}
    data = _data_home()
    ident = "hypede-" + slug(media_dir.name)
    if pack.get("sounds") and (media_dir / "sound-theme").is_dir():
        _link(data / "sounds" / ident, media_dir / "sound-theme")
        theme.setdefault("sounds", {})["theme"] = ident
    if pack.get("icons") and (media_dir / "icon-theme").is_dir():
        _link(data / "icons" / ident, media_dir / "icon-theme")
        theme.setdefault("icons", {})["theme"] = ident
    css = next(media_dir.glob("shell-*.css"), None) if pack.get("css") else None
    settings, schema = _settings(SHELL)
    if settings and schema.has_key("theme-stylesheet"):
        settings.set_string("theme-stylesheet", str(css or ""))
    return theme


def _extract_media(theme, target_dir, check=True):
    """Встроенные файлы → в каталог темы; адреса embedded:ИМЯ → file://."""
    files = theme.get("files") or {}
    if not isinstance(files, dict):
        return theme
    written = {}
    for name, blob in files.items():
        safe = Path(str(name)).name
        if not safe or safe.startswith(".") or Path(safe).suffix.lower() not in MEDIA_EXT or not isinstance(blob, str):
            continue
        try:
            raw = base64.b64decode(blob, validate=True)
        except ValueError:
            continue
        if len(raw) > MAX_EMBED:
            continue
        out = safe
        if check:
            try:
                out, raw = check_media(safe, raw)
            except (ThemeError, UnicodeDecodeError, SyntaxError) as e:
                print(f"hypede-theme: {safe} пропущен: {e}", file=sys.stderr)
                continue
        target_dir.mkdir(parents=True, exist_ok=True)
        (target_dir / out).write_bytes(raw)
        written[safe] = (target_dir / out).resolve().as_uri()
    for group, field in MEDIA_KEYS:
        value = (theme.get(group) or {}).get(field)
        if isinstance(value, str) and value.startswith("embedded:"):
            theme[group][field] = written.get(Path(value[9:]).name, "")
    theme.pop("files", None)
    return theme


def apply(theme, media_dir=None):
    """Записать значения темы. Возвращает число применённых ключей."""
    count = 0
    applied = set()
    if media_dir is not None:
        activate_pack(theme, media_dir)
    for group, rows in TABLE.items():
        values = theme.get(group)
        if not isinstance(values, dict):
            continue
        for field, schema_id, key in rows:
            if field not in values:
                continue
            settings, schema = _settings(schema_id)
            if not settings or not schema.has_key(key):
                continue
            value = values[field]
            if (group, field) in MEDIA_KEYS and isinstance(value, str) and \
                    not _safe_uri(value, strict=bool(theme.get("source") or theme.get("imported"))):
                continue
            variant = _variant_for(schema, key, value)
            if variant is None:
                continue
            settings.set_value(key, variant)
            applied.add(f"{schema_id} {key}")
            count += 1
    # Что меняла прошлая тема, а эта не задаёт, — к умолчанию
    leftovers = {f"{s} {k}" for g, f in RESET_IF_MISSING for f2, s, k in TABLE[g] if f2 == f}
    try:
        leftovers |= set(json.loads(APPLIED.read_text(encoding="utf-8")))
    except (OSError, ValueError, TypeError):
        pass
    for entry in leftovers - applied:
        schema_id, _, key = entry.partition(" ")
        settings, schema = _settings(schema_id)
        if settings and schema.has_key(key):
            settings.reset(key)
    if media_dir is not None:
        APPLIED.parent.mkdir(parents=True, exist_ok=True)
        APPLIED.write_text(json.dumps(sorted(applied)), encoding="utf-8")
    settings, schema = _settings(SHELL)
    if settings and schema.has_key("theme-name"):
        settings.set_string("theme-name", str(theme.get("name", ""))[:200])
    Gio, _ = _gio()
    Gio.Settings.sync()
    return count


@contextlib.contextmanager
def busy():
    """Пока тема применяется, оболочка показывает экран загрузки."""
    Gio, _ = _gio()
    source = Gio.SettingsSchemaSource.get_default()
    schema = source.lookup(SHELL, True) if source else None
    flag = Gio.Settings.new(SHELL) if schema and schema.has_key("theme-busy") else None
    if flag:
        flag.set_boolean("theme-busy", True)
        Gio.Settings.sync()
        time.sleep(0.3)
    try:
        yield
    finally:
        if flag:
            flag.set_boolean("theme-busy", False)
            Gio.Settings.sync()


# Список, сохранение, экспорт

def _summary(path, builtin):
    try:
        t = load(path)
    except ThemeError:
        return None
    colors = t.get("colors") or {}
    wall = t.get("wallpaper") or {}
    pack = t.get("pack") if isinstance(t.get("pack"), dict) else {}
    return {
        "id": ("builtin:" if builtin else "user:") + path.stem,
        "name": str(t.get("name") or path.stem),
        "author": str(t.get("author") or ""),
        "description": str(t.get("description") or ""),
        "builtin": builtin,
        "path": str(path),
        "scheme": colors.get("scheme", "default"),
        "accent": colors.get("accent") or "",
        "gnomeAccent": colors.get("gnome-accent") or "blue",
        "shelf": colors.get("shelf") or "",
        "menus": colors.get("menus") or "",
        "wallpaper": wall.get("dark") if colors.get("scheme") == "prefer-dark" else wall.get("light", ""),
        "source": str(t.get("source") or ""),
        "sounds": bool(t.get("sound-files") or pack.get("sounds")),
        "icons": bool(t.get("icon-files") or pack.get("icons")),
        "css": bool(t.get("shell-css") or pack.get("css")),
    }


def themes():
    out, seen = [], set()
    for d in system_dirs():
        for p in sorted(d.glob("*.json"), key=lambda p: (p.stem != "hypede", p.stem)):
            if p.stem not in seen:
                seen.add(p.stem)
                s = _summary(p, True)
                if s:
                    out.append(s)
    if USER_DIR.is_dir():
        for p in sorted(USER_DIR.glob("*.json")):
            s = _summary(p, False)
            if s:
                out.append(s)
    return out


def resolve(ref):
    """ID из списка или путь к файлу → путь."""
    if ref.startswith("builtin:"):
        for d in system_dirs():
            p = d / f"{ref[8:]}.json"
            if p.is_file():
                return p
    elif ref.startswith("user:"):
        p = USER_DIR / f"{Path(ref[5:]).name}.json"
        if p.is_file():
            return p
    elif Path(ref).is_file():
        return Path(ref)
    raise ThemeError(f"тема «{ref}» не найдена")


def _embed(theme):
    """Файлы обоев, которых нет в системных каталогах, — внутрь темы."""
    Gio, _ = _gio()
    files = {}
    for group, field in MEDIA_KEYS:
        value = (theme.get(group) or {}).get(field)
        if not isinstance(value, str) or not value.startswith("file://"):
            continue
        path = Path(Gio.File.new_for_uri(value).get_path() or "")
        if not path.is_file() or str(path).startswith(("/usr/", "/opt/")):
            continue
        if path.suffix.lower() not in MEDIA_EXT or path.stat().st_size > MAX_EMBED:
            continue
        name = path.name
        while name in files and files[name][0] != path:
            name = f"{Path(name).stem}-1{path.suffix}"
        files[name] = (path, None)
        theme[group][field] = f"embedded:{name}"
    if files:
        theme["files"] = {n: base64.b64encode(p.read_bytes()).decode() for n, (p, _) in files.items()}
    return _embed_pack(theme)


def _b64(path):
    return base64.b64encode(path.read_bytes()).decode()


def _embed_pack(theme):
    """Звуки, значки и CSS текущей темы — внутрь файла."""
    data = _data_home()
    settings, schema = _settings(SHELL)
    css = settings.get_string("theme-stylesheet") if settings and schema.has_key("theme-stylesheet") else ""
    if css and Path(css).is_file():
        theme["shell-css"] = Path(css).read_text(encoding="utf-8")
    sound = (theme.get("sounds") or {}).get("theme", "")
    stereo = data / "sounds" / sound / "stereo"
    if sound.startswith("hypede-") and stereo.is_dir():
        theme["sound-files"] = {p.name: _b64(p) for p in sorted(stereo.iterdir()) if SOUND_NAME.match(p.name)}
        theme["sounds"].pop("theme")
    icon = (theme.get("icons") or {}).get("theme", "")
    root = data / "icons" / icon
    if icon.startswith("hypede-") and (root / "scalable").is_dir():
        files = {str(p.relative_to(root / "scalable")): p for p in sorted((root / "scalable").glob("*/*"))}
        theme["icon-files"] = {n: _b64(p) for n, p in files.items() if ICON_NAME.match(n)}
        inherits = re.search(r"^Inherits=([^,\n]+)", (root / "index.theme").read_text(encoding="utf-8"), re.M)
        theme["icons"]["theme"] = inherits.group(1) if inherits else "Adwaita"
    return theme


def save(name, author=""):
    USER_DIR.mkdir(parents=True, exist_ok=True)
    base = slug(name)
    path = USER_DIR / f"{base}.json"
    theme = current(name, author)
    media_dir = USER_DIR / base
    theme = unpack(_embed(theme), media_dir, check=False)
    path.write_text(json.dumps(theme, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    settings, _ = _settings(SHELL)
    if settings:
        settings.set_string("theme-name", name)
        _gio()[0].Settings.sync()
    return "user:" + base


def export(path, name="", author="", embed=True, ref=None):
    theme = load(resolve(ref)) if ref else current(name, author)
    if name:
        theme["name"] = name
    if author:
        theme["author"] = author
    if not theme.get("name"):
        settings, _ = _settings(SHELL)
        theme["name"] = (settings.get_string("theme-name") if settings else "") or "My theme"
    if embed:
        theme = _embed(theme)
    Path(path).write_text(json.dumps(theme, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")


def import_(path):
    theme = load(path)
    name = str(theme.get("name") or Path(path).stem)[:200]
    base = slug(name)
    target = USER_DIR / f"{base}.json"
    n = 2
    while target.exists():
        target = USER_DIR / f"{base}-{n}.json"
        n += 1
    USER_DIR.mkdir(parents=True, exist_ok=True)
    theme = unpack(theme, USER_DIR / target.stem)
    theme["name"] = name
    theme["imported"] = True
    target.write_text(json.dumps(theme, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    return "user:" + target.stem


def delete(ref):
    if not ref.startswith("user:"):
        raise ThemeError("встроенные темы удалить нельзя")
    path = resolve(ref)
    import shutil
    media = USER_DIR / path.stem
    path.unlink()
    for kind in ("sounds", "icons"):
        link = _data_home() / kind / ("hypede-" + slug(path.stem))
        if link.is_symlink():
            link.unlink()
    shutil.rmtree(media, ignore_errors=True)


# Магазин тем
STORE_INDEX = os.environ.get("HYPEDE_STORE_INDEX") or \
    "https://raw.githubusercontent.com/hypede/hypede/main/store/themes.json"
STORE_ISSUE = "https://github.com/hypede/hypede/issues/new?template=theme.yml&title=Theme:+{repo}&repo={repo}"
REPO = re.compile(r"^(?:(?:https?://)?(?:www\.)?github\.com/)?([A-Za-z0-9](?:[A-Za-z0-9-]{0,38}))/([A-Za-z0-9._-]{1,100}?)(?:\.git)?(?:/.*)?$")
CACHE_DIR = Path(os.environ.get("XDG_CACHE_HOME") or Path.home() / ".cache") / "hypede/store"


def parse_repo(text):
    m = REPO.match(text.strip().rstrip("/"))
    if not m or m.group(2) in (".", ".."):
        raise ThemeError(f"«{text}» — не адрес репозитория GitHub (нужно github.com/автор/репозиторий)")
    return f"{m.group(1)}/{m.group(2)}"


def fetch(url, limit=MAX_EMBED * 3 // 2):
    import urllib.error
    import urllib.request
    req = urllib.request.Request(url, headers={"User-Agent": "hypede-theme"})
    try:
        with urllib.request.urlopen(req, timeout=20) as r:
            data = r.read(limit + 1)
    except urllib.error.HTTPError as e:
        raise ThemeError("файл не найден" if e.code == 404 else f"GitHub ответил {e.code}")
    except (urllib.error.URLError, OSError) as e:
        raise ThemeError(f"нет связи с GitHub ({getattr(e, 'reason', e)})")
    if len(data) > limit:
        raise ThemeError("файл слишком большой")
    return data


SHA = re.compile(r"^[0-9a-f]{40}$")
OFFICIAL = "hypede/hypede"


def _raw(repo, path, ref="HEAD"):
    return f"https://raw.githubusercontent.com/{repo}/{ref}/{path}"


def validate(theme):
    """Все встроенные файлы темы проходят check_media — иначе ThemeError."""
    files = theme.get("files") or {}
    if not isinstance(files, dict):
        raise ThemeError("поле files должно быть объектом")
    for name, blob in files.items():
        safe = Path(str(name)).name
        try:
            raw = base64.b64decode(blob, validate=True)
        except (ValueError, TypeError):
            raise ThemeError(f"{safe}: испорченный base64")
        if len(raw) > MAX_EMBED:
            raise ThemeError(f"{safe}: файл больше {MAX_EMBED >> 20} МБ")
        try:
            check_media(safe, raw)
        except (UnicodeDecodeError, SyntaxError) as e:
            raise ThemeError(f"{safe}: {e}")
    for name, raw in _entries(theme, "sound-files", SOUND_NAME):
        check_sound(name, raw)
    for name, raw in _entries(theme, "icon-files", ICON_NAME):
        try:
            check_icon(name, raw)
        except (UnicodeDecodeError, SyntaxError) as e:
            raise ThemeError(f"{name}: {e}")
    if "shell-css" in theme:
        clean_css(theme["shell-css"])


def fetch_theme(repo, path="theme.json", ref="HEAD"):
    try:
        text = fetch(_raw(repo, path, ref)).decode("utf-8")
    except UnicodeDecodeError:
        raise ThemeError(f"{repo}: {path} — не текстовый файл")
    except ThemeError as e:
        raise ThemeError(f"{repo}: нет {path} в корне репозитория" if "не найден" in str(e) else f"{repo}: {e}")
    theme = parse(text, path)
    if not str(theme.get("name") or "").strip():
        raise ThemeError(f"{repo}: у темы нет названия (поле name)")
    return theme


def _store_entry(entry):
    repo = parse_repo(str(entry.get("repo", "")))
    path = str(entry.get("path") or "theme.json")
    commit = str(entry.get("commit") or "")
    if not SHA.match(commit) and repo.lower() != OFFICIAL:
        raise ThemeError(f"{repo}: в каталоге нет коммита")
    ref = commit or "HEAD"
    theme = fetch_theme(repo, path, ref)
    colors = theme.get("colors") or {}
    wall = theme.get("wallpaper") or {}
    wallpaper = wall.get("dark") if colors.get("scheme") == "prefer-dark" else wall.get("light", "")
    preview = ""
    CACHE_DIR.mkdir(parents=True, exist_ok=True)
    target = CACHE_DIR / (repo.replace("/", "_") + "_" + Path(path).stem + ".png")
    try:
        raw = fetch(_raw(repo, str(Path(path).with_suffix(".png")) if path != "theme.json" else "preview.png", ref),
                    4 * 1024 * 1024)
        _, raw = check_media("preview.png", raw, max_side=1280)
        target.write_bytes(raw)
        preview = target.as_uri()
    except ThemeError:
        pass
    return {
        "id": f"store:{repo}:{path}",
        "repo": repo,
        "path": path,
        "ref": f"{repo}:{path}" + (f"@{commit}" if commit else ""),
        "verified": entry.get("verified") is True,
        "url": f"https://github.com/{repo}",
        "name": str(theme.get("name"))[:80],
        "author": str(theme.get("author") or repo.split("/")[0])[:80],
        "description": str(theme.get("description") or "")[:300],
        "scheme": colors.get("scheme", "default"),
        "accent": colors.get("accent") or "",
        "gnomeAccent": colors.get("gnome-accent") or "blue",
        "shelf": colors.get("shelf") or "",
        "menus": colors.get("menus") or "",
        "wallpaper": wallpaper if isinstance(wallpaper, str) and wallpaper.startswith("file:///usr/") else "",
        "preview": preview,
    }


# Каталог extensions.hypede.xyz
SITE_API = (os.environ.get("HYPEDE_SITE_API") or "https://api.extensions.hypede.xyz").rstrip("/")
SITE_PAGE = "https://extensions.hypede.xyz/catalog/#/item/theme/{slug}"
SLUG = re.compile(r"^[a-z0-9-]{1,60}$")


def _site_json(path):
    return json.loads(fetch(SITE_API + path, 2 * 1024 * 1024).decode("utf-8"))


def _site_entry(item):
    slug = str(item.get("slug", ""))
    version = item.get("version") or {}
    sha = str(version.get("sha256") or "")
    if not SLUG.match(slug) or not re.fullmatch(r"[0-9a-f]{64}", sha):
        return None
    meta = version.get("meta") or {}
    preview = ""
    if str(item.get("preview", "")).startswith(SITE_API + "/media/"):
        target = CACHE_DIR / f"site_{slug}.png"
        try:
            _, raw = check_media("preview.png", fetch(item["preview"], 4 * 1024 * 1024), max_side=1280)
            target.write_bytes(raw)
            preview = target.as_uri()
        except ThemeError:
            pass
    author = item.get("author") or {}
    accent = str(meta.get("accent") or "")
    return {
        "id": f"site:{slug}",
        "repo": "",
        "path": "",
        "ref": f"site:{slug}@{sha}",
        "verified": True,
        "url": SITE_PAGE.format(slug=slug),
        "name": str(item.get("name") or meta.get("name") or slug)[:80],
        "author": str(author.get("displayName") or author.get("handle") or "")[:80],
        "description": str(item.get("summary") or "")[:300],
        "scheme": str(meta.get("scheme") or "default"),
        "accent": accent if HEX.match(accent) else "",
        "gnomeAccent": "blue",
        "shelf": "",
        "menus": "",
        "wallpaper": "",
        "preview": preview,
    }


def site_store():
    """Темы с extensions.hypede.xyz (только одобренные)."""
    from concurrent.futures import ThreadPoolExecutor
    items = []
    for page in (1, 2, 3):
        batch = _site_json(f"/api/items?kind=theme&sort=popular&page={page}").get("items") or []
        items += [i for i in batch if isinstance(i, dict)]
        if len(batch) < 30:
            break
    CACHE_DIR.mkdir(parents=True, exist_ok=True)
    with ThreadPoolExecutor(8) as pool:
        return [e for e in pool.map(_site_entry, items) if e]


def _install_site(ref):
    """site:имя[@sha256] — скачать тему с сайта и проверить контрольную сумму."""
    import hashlib
    slug, _, pinned = ref[len("site:"):].partition("@")
    if not SLUG.match(slug) or (pinned and not re.fullmatch(r"[0-9a-f]{64}", pinned)):
        raise ThemeError("неверная ссылка на тему")
    item = _site_json(f"/api/items/theme/{slug}")
    version = item.get("version") or {}
    url, sha = str(version.get("download") or ""), str(version.get("sha256") or "")
    if not url.startswith(SITE_API + "/"):
        raise ThemeError("у темы нет файла для скачивания")
    if pinned and pinned != sha:
        raise ThemeError("тема обновилась — обновите магазин и попробуйте ещё раз")
    raw = fetch(url, MAX_EMBED * 3 // 2)
    if hashlib.sha256(raw).hexdigest() != sha:
        raise ThemeError("файл темы повреждён (не совпала контрольная сумма)")
    try:
        theme = parse(raw.decode("utf-8"), f"{slug}.json")
    except UnicodeDecodeError:
        raise ThemeError("файл темы — не текст")
    validate(theme)
    theme["source"] = f"site:{slug}"
    return theme


def store():
    """Магазин тем."""
    from concurrent.futures import ThreadPoolExecutor
    cache = CACHE_DIR / "store.json"
    cached = []
    if cache.is_file():
        try:
            cached = json.loads(cache.read_text(encoding="utf-8"))
        except ValueError:
            cached = []
    github_error = None
    try:
        index = json.loads(fetch(STORE_INDEX, 1024 * 1024))
        entries = [e for e in index.get("themes", []) if isinstance(e, dict)][:200]
    except (ThemeError, ValueError, AttributeError) as e:
        entries, github_error = None, e

    def one(entry):
        try:
            return _store_entry(entry)
        except ThemeError:
            return None
    if entries is not None:
        with ThreadPoolExecutor(8) as pool:
            out = [t for t in pool.map(one, entries) if t]
    else:
        out = [t for t in cached if t.get("repo")]
    try:
        site = site_store()
    except (ThemeError, ValueError, AttributeError, TypeError):
        site = None
    if entries is None and site is None:
        if cached:
            return cached
        raise ThemeError(f"каталог недоступен: {github_error}")
    out += site if site is not None else [t for t in cached if not t.get("repo")]
    installed = {t["source"] for t in themes() if t.get("source")}
    for t in out:
        source = f"{t['repo']}:{t['path']}" if t["repo"] else t["id"]
        t["installed"] = source in installed
    CACHE_DIR.mkdir(parents=True, exist_ok=True)
    cache.write_text(json.dumps(out, ensure_ascii=False), encoding="utf-8")
    return out


def install(ref):
    """owner/repo, ссылка на репозиторий или owner/repo:путь/к/теме.json[@коммит]."""
    import tempfile
    if ref.startswith("site:"):
        theme = _install_site(ref)
    else:
        repo, _, path = ref.partition(":") if not ref.startswith(("http:", "https:")) else (ref, "", "")
        path, _, commit = path.partition("@")
        if commit and not SHA.match(commit):
            raise ThemeError("неверный коммит")
        repo = parse_repo(repo)
        path = path or "theme.json"
        theme = fetch_theme(repo, path, commit or "HEAD")
        validate(theme)
        theme["source"] = f"{repo}:{path}"
    for t in themes():
        if t.get("source") == theme["source"] and t["id"].startswith("user:"):
            delete(t["id"])
    with tempfile.TemporaryDirectory() as d:
        tmp = Path(d) / "theme.json"
        tmp.write_text(json.dumps(theme, ensure_ascii=False), encoding="utf-8")
        return import_(tmp)


def check(ref):
    repo = parse_repo(ref)
    theme = fetch_theme(repo)
    validate(theme)
    return {"repo": repo, "name": str(theme.get("name")), "issue": STORE_ISSUE.format(repo=repo)}


def _prepare(ref, direct=False):
    """Тема и каталог её файлов перед применением."""
    path = resolve(ref)
    theme = load(path)
    if direct:
        for key in ("imported", "source", "files", "sound-files", "icon-files", "shell-css", "pack"):
            theme.pop(key, None)
        return theme, None
    if ref.startswith("builtin:"):
        media = USER_DIR / f"builtin-{path.stem}"
        return unpack(theme, media, check=False), media
    if not ref.startswith("user:"):
        path = resolve(import_(path))
        theme = load(path)
    return unpack(theme, path.parent / path.stem, check=False), path.parent / path.stem


def main(argv=None):
    import argparse
    if "HypeDE" in os.environ.get("XDG_CURRENT_DESKTOP", "").split(":") and "DCONF_PROFILE" not in os.environ:
        os.environ["DCONF_PROFILE"] = "hypede"
    p = argparse.ArgumentParser(prog="hypede-theme", description="Темы HypeDE")
    sub = p.add_subparsers(dest="cmd", required=True)
    sub.add_parser("list")
    sub.add_parser("current")
    a = sub.add_parser("apply"); a.add_argument("theme")
    a.add_argument("--direct", action="store_true", help="свой файл: применить, не добавляя в темы")
    s = sub.add_parser("save"); s.add_argument("name"); s.add_argument("--author", default="")
    e = sub.add_parser("export"); e.add_argument("file"); e.add_argument("--name", default="")
    e.add_argument("--author", default=""); e.add_argument("--no-embed", action="store_true")
    e.add_argument("--theme", default=None, help="экспортировать эту тему, а не текущий вид")
    i = sub.add_parser("import"); i.add_argument("file")
    d = sub.add_parser("delete"); d.add_argument("theme")
    sub.add_parser("store")
    n = sub.add_parser("install"); n.add_argument("repo"); n.add_argument("--apply", action="store_true")
    c = sub.add_parser("check"); c.add_argument("repo")
    args = p.parse_args(argv)
    try:
        if args.cmd == "list":
            print(json.dumps(themes(), ensure_ascii=False))
        elif args.cmd == "current":
            print(json.dumps(current(), ensure_ascii=False, indent=2))
        elif args.cmd == "apply":
            with busy():
                print(apply(*_prepare(args.theme, args.direct)))
        elif args.cmd == "save":
            print(save(args.name, args.author))
        elif args.cmd == "export":
            export(args.file, args.name, args.author, not args.no_embed, args.theme)
        elif args.cmd == "import":
            print(import_(args.file))
        elif args.cmd == "delete":
            delete(args.theme)
        elif args.cmd == "store":
            print(json.dumps(store(), ensure_ascii=False))
        elif args.cmd == "install":
            ref = install(args.repo)
            if args.apply:
                with busy():
                    apply(*_prepare(ref))
            print(ref)
        elif args.cmd == "check":
            print(json.dumps(check(args.repo), ensure_ascii=False))
    except ThemeError as e:
        print(f"hypede-theme: {e}", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
