"""Документ темы для «Студии тем»: поля, значения, файлы пакета. Без GTK."""

from __future__ import annotations

import base64
import copy
import json
import os
import sys
from pathlib import Path

for path in (os.environ.get("HYPEDE_THEME_DIR"), "/usr/share/hypede/theme",
             str(Path(__file__).resolve().parents[2] / "theme")):
    if path and (Path(path) / "hypede_theme.py").is_file():
        sys.path.insert(0, path)
        break

import hypede_theme as ht  # noqa: E402

LIVE = ["", "hypede:waves", "hypede:aurora", "hypede:bokeh", "hypede:mesh"]
BUTTONS = ["appmenu:minimize,maximize,close", "appmenu:close", ":close", "close,minimize,maximize:"]
FONT_FIELDS = {("fonts", "interface"), ("fonts", "documents"), ("fonts", "monospace")}
THEME_FIELDS = {("icons", "theme"): "icons", ("icons", "cursor"): "cursors", ("sounds", "theme"): "sounds"}
# События freedesktop, которые слышно в HypeDE
SOUND_EVENTS = ["desktop-login", "desktop-logout", "message-new-instant", "bell", "dialog-information",
                "dialog-warning", "dialog-error", "complete", "device-added", "device-removed",
                "audio-volume-change", "screen-capture", "trash-empty", "power-plug", "power-unplug",
                "battery-low", "network-connectivity-established", "network-connectivity-lost"]
SOUND_EXT = (".oga", ".ogg", ".wav")
ICON_CATEGORIES = ["apps", "places", "mimetypes", "status", "devices", "actions", "categories", "emblems"]
CATALOG_LIMIT = 4 * 1024 * 1024


class Field:
    """Одно поле темы: группа, имя и как его править."""

    def __init__(self, group, name, schema_id, key):
        self.group, self.name, self.schema_id, self.key = group, name, schema_id, key
        settings, schema = ht._settings(schema_id)
        self.available = bool(settings and schema.has_key(key))
        self.kind, self.choices, self.range = "text", [], None
        if not self.available:
            return
        info = schema.get_key(key)
        vtype = info.get_value_type().dup_string()
        rtype, rvalue = info.get_range().unpack()
        if (group, name) in ht.MEDIA_KEYS and name != "live":
            self.kind = "media"
        elif key in ht.COLOR_KEYS:
            self.kind = "color"
        elif (group, name) in FONT_FIELDS:
            self.kind = "font"
        elif (group, name) in THEME_FIELDS:
            self.kind = "installed"
        elif (group, name) == ("wallpaper", "live"):
            self.kind, self.choices = "choice", LIVE
        elif (group, name) == ("windows", "buttons"):
            self.kind, self.choices = "choice", BUTTONS
        elif vtype == "b":
            self.kind = "bool"
        elif rtype == "enum":
            self.kind, self.choices = "choice", list(rvalue)
        elif vtype in ("i", "u", "d"):
            self.kind = "number"
            self.range = tuple(rvalue) if rtype == "range" else (0, 10000)
            self.digits = 2 if vtype == "d" else 0

    def default(self):
        settings, _ = ht._settings(self.schema_id)
        return ht._to_json(settings.get_value(self.key))


def fields():
    """Все поля темы по группам — в порядке TABLE."""
    return {group: [f for f in (Field(group, *row) for row in rows) if f.available]
            for group, rows in ht.TABLE.items()}


def installed(kind):
    """Установленные темы значков, курсоров или звуков."""
    dirs = [Path(d) for d in (os.environ.get("XDG_DATA_DIRS") or "/usr/local/share:/usr/share").split(":") if d]
    dirs.append(ht._data_home())
    sub = {"icons": "icons", "cursors": "icons", "sounds": "sounds"}[kind]
    names = set()
    for base in dirs:
        for d in (base / sub).glob("*"):
            if kind == "cursors" and (d / "cursors").is_dir():
                names.add(d.name)
            elif kind != "cursors" and (d / "index.theme").is_file() and d.name not in ("default", "hicolor"):
                names.add(d.name)
    return sorted(names, key=str.lower)


class Document:
    """Тема, которую правят: словарь в формате hypede-theme 2."""

    def __init__(self, theme=None):
        self.theme = copy.deepcopy(theme) if theme else {"hypede-theme": ht.FORMAT, "name": "", "author": ""}
        self.theme["hypede-theme"] = ht.FORMAT
        self.dirty = False

    @classmethod
    def from_current(cls):
        return cls(ht._embed(ht.current()))

    @classmethod
    def from_ref(cls, ref):
        """Тема из списка (builtin:/user:) или файл; картинки и пакет — внутрь документа."""
        path = ht.resolve(ref)
        theme = ht.load(path)
        media = path.parent / path.stem
        if theme.get("pack") or not theme.get("files"):
            theme = _repack(theme, media)
        doc = cls(theme)
        doc.theme.pop("imported", None)
        doc.theme.pop("source", None)
        return doc

    # Значения полей

    def get(self, field):
        return (self.theme.get(field.group) or {}).get(field.name)

    def has(self, field):
        return field.name in (self.theme.get(field.group) or {})

    def set(self, field, value):
        self.theme.setdefault(field.group, {})[field.name] = value
        self.dirty = True

    def unset(self, field):
        group = self.theme.get(field.group) or {}
        group.pop(field.name, None)
        if not group:
            self.theme.pop(field.group, None)
        self.dirty = True

    def meta(self, key, value=None):
        if value is None:
            return str(self.theme.get(key) or "")
        self.theme[key] = value
        self.dirty = True

    # Файлы

    def _put(self, key, name, raw):
        self.theme.setdefault(key, {})[name] = base64.b64encode(raw).decode()
        self.dirty = True

    def _drop(self, key, name):
        files = self.theme.get(key) or {}
        files.pop(name, None)
        if not files:
            self.theme.pop(key, None)
        self.dirty = True

    def media(self, field, path):
        """Картинка или видео внутрь темы, поле ссылается на embedded:имя."""
        path = Path(path)
        name = path.name
        while name in (self.theme.get("files") or {}) and self.get(field) != f"embedded:{name}":
            name = f"{Path(name).stem}-1{path.suffix}"
        self._put("files", name, path.read_bytes())
        self.set(field, f"embedded:{name}")

    def media_bytes(self, value):
        """Байты картинки по значению поля (embedded: или file://)."""
        if not isinstance(value, str) or not value:
            return None
        if value.startswith("embedded:"):
            blob = (self.theme.get("files") or {}).get(value[9:])
            return base64.b64decode(blob) if blob else None
        if value.startswith("file://"):
            from urllib.parse import unquote
            path = Path(unquote(value[7:]))
            return path.read_bytes() if path.is_file() else None
        return None

    def sounds(self):
        return {Path(n).stem: n for n in self.theme.get("sound-files") or {}}

    def set_sound(self, event, path):
        path = Path(path)
        for old in [n for n in self.theme.get("sound-files") or {} if Path(n).stem == event]:
            self._drop("sound-files", old)
        self._put("sound-files", event + path.suffix.lower().replace(".ogg", ".oga"), path.read_bytes())

    def remove_sound(self, event):
        for name in [n for n in self.theme.get("sound-files") or {} if Path(n).stem == event]:
            self._drop("sound-files", name)

    def sound_bytes(self, event):
        name = self.sounds().get(event)
        return base64.b64decode(self.theme["sound-files"][name]) if name else None

    def icons(self):
        return sorted(self.theme.get("icon-files") or {})

    def set_icon(self, category, name, path):
        path = Path(path)
        for old in [n for n in self.icons() if n.rsplit(".", 1)[0] == f"{category}/{name}"]:
            self._drop("icon-files", old)
        key = f"{category}/{name}{path.suffix.lower()}"
        if not ht.ICON_NAME.match(key):
            raise ht.ThemeError(f"{key}: такое имя значка не подходит")
        self._put("icon-files", key, path.read_bytes())
        return key

    def remove_icon(self, key):
        self._drop("icon-files", key)

    def icon_bytes(self, key):
        blob = (self.theme.get("icon-files") or {}).get(key)
        return base64.b64decode(blob) if blob else None

    def css(self):
        return str(self.theme.get("shell-css") or "")

    def set_css(self, text):
        if text.strip():
            self.theme["shell-css"] = text
        else:
            self.theme.pop("shell-css", None)
        self.dirty = True

    # Целиком

    def to_json(self):
        return json.dumps(self.theme, ensure_ascii=False, indent=2) + "\n"

    def size(self):
        return len(self.to_json().encode())

    def problems(self):
        """Что не так с темой: пустой список — можно сохранять и публиковать."""
        out = []
        if not self.meta("name").strip():
            out.append("no-name")
        try:
            ht.validate(self.theme)
        except ht.ThemeError as e:
            out.append(str(e))
        return out

    def save(self, path):
        Path(path).write_text(self.to_json(), encoding="utf-8")
        self.dirty = False

    def install(self):
        """В свои темы HypeDE под этим именем (прежняя версия заменяется)."""
        import tempfile
        target = "user:" + ht.slug(self.meta("name"))
        try:
            ht.delete(target)
        except ht.ThemeError:
            pass
        with tempfile.TemporaryDirectory() as d:
            tmp = Path(d) / "theme.json"
            tmp.write_text(self.to_json(), encoding="utf-8")
            ref = ht.import_(tmp)
        self.dirty = False
        return ref


def _repack(theme, media):
    """Распакованная тема (звуки, значки, CSS в каталоге) → снова один документ."""
    theme = copy.deepcopy(theme)
    pack = theme.pop("pack", None) or {}
    stereo = media / "sound-theme" / "stereo"
    if pack.get("sounds") and stereo.is_dir():
        theme["sound-files"] = {p.name: ht._b64(p) for p in sorted(stereo.iterdir()) if ht.SOUND_NAME.match(p.name)}
    scalable = media / "icon-theme" / "scalable"
    if pack.get("icons") and scalable.is_dir():
        theme["icon-files"] = {str(p.relative_to(scalable)): ht._b64(p) for p in sorted(scalable.glob("*/*"))
                               if ht.ICON_NAME.match(str(p.relative_to(scalable)))}
        theme.setdefault("icons", {})["theme"] = pack.get("icon-base") or "Adwaita"
    css = next(media.glob("shell-*.css"), None) if media.is_dir() else None
    if pack.get("css") and css:
        theme["shell-css"] = css.read_text(encoding="utf-8")
    # Обои из каталога темы — внутрь файла
    files = {}
    for group, field in ht.MEDIA_KEYS:
        value = (theme.get(group) or {}).get(field)
        if isinstance(value, str) and value.startswith("file://") and media.is_dir():
            path = Path(value[7:])
            if path.parent == media and path.is_file():
                files[path.name] = ht._b64(path)
                theme[group][field] = f"embedded:{path.name}"
    if files:
        theme["files"] = files
    return theme
