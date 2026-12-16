"""Настройка HypeDE помощником."""

from __future__ import annotations

import json
import os
import re
from dataclasses import dataclass, field

from gi.repository import Gio, GLib

SHELL = "dev.hypede.shell"
IFACE = "org.gnome.desktop.interface"
WALLPAPERS = "/usr/share/hypede/wallpapers"


@dataclass(frozen=True)
class Tweak:
    name: str
    schema: str
    key: str
    en: str
    ru: str
    # Понятные значения → значения ключа
    aliases: dict = field(default_factory=dict)
    # Значение ключа наоборот
    invert: bool = False
    # Пределы для ключей без диапазона в схеме
    limits: tuple | None = None
    # Строка — только цвет #rrggbb
    color: bool = False

    def label(self, ru: bool) -> str:
        return self.ru if ru else self.en


def _t(name, schema, key, en, ru, **kw) -> Tweak:
    return Tweak(name, schema, key, en, ru, **kw)


CATALOG: dict[str, Tweak] = {t.name: t for t in (
    _t("dark-style", IFACE, "color-scheme", "Dark style", "Тёмная тема",
       aliases={"dark": "prefer-dark", "light": "default", "on": "prefer-dark", "off": "default",
                "true": "prefer-dark", "false": "default"}),
    _t("accent-color", IFACE, "accent-color", "Accent color", "Цвет акцента"),
    _t("text-scale", IFACE, "text-scaling-factor", "Text size (1 = normal)", "Размер текста (1 — обычный)",
       limits=(0.75, 2.0)),
    _t("animations", IFACE, "enable-animations", "Animations", "Анимации"),
    _t("cursor-size", IFACE, "cursor-size", "Pointer size", "Размер указателя", limits=(16, 96)),
    _t("wallpaper", "org.gnome.desktop.background", "picture-uri", "Wallpaper (file path or a HypeDE wallpaper name)",
       "Обои (путь к файлу или имя обоев HypeDE)"),
    _t("liquid-glass", SHELL, "liquid-glass", "Liquid Glass", "Жидкое стекло"),
    _t("lite-mode", SHELL, "lite-mode", "Lite mode (fewer effects)", "Лёгкий режим (меньше эффектов)"),
    _t("accent-custom", SHELL, "accent-custom", "Custom accent color #rrggbb (empty — system)",
       "Свой цвет акцента #rrggbb (пусто — системный)", color=True),
    _t("corner-radius", SHELL, "corner-radius", "Corner radius of menus and launcher",
       "Скругление меню и лаунчера"),
    _t("adaptive-wallpaper", SHELL, "wallpaper-adaptive", "Wallpaper tint follows time and weather",
       "Оттенок обоев по времени и погоде"),
    _t("dark-at-night", SHELL, "adaptive-dark-style", "Dark style from sunset to sunrise",
       "Тёмная тема от заката до рассвета"),
    _t("snow", SHELL, "snow", "Snow", "Снег", aliases={"on": "always", "off": "never", "true": "always",
                                                       "false": "never"}),
    _t("night-light", "org.gnome.settings-daemon.plugins.color", "night-light-enabled", "Night light",
       "Ночной свет"),
    _t("night-light-temperature", "org.gnome.settings-daemon.plugins.color", "night-light-temperature",
       "Night light warmth, K (1700 warm — 4700 cool)", "Теплота ночного света, K (1700 тёплый — 4700 холодный)",
       limits=(1700, 4700)),
    _t("shelf-position", SHELL, "shelf-position", "Shelf position", "Положение полки"),
    _t("shelf-alignment", SHELL, "shelf-alignment", "Shelf icons alignment", "Значки на полке"),
    _t("shelf-style", SHELL, "shelf-style", "Shelf style", "Вид полки",
       aliases={"dock": "floating", "panel": "full"}),
    _t("shelf-autohide", SHELL, "shelf-autohide", "Hide the shelf under windows", "Прятать полку под окнами"),
    _t("shelf-size", SHELL, "shelf-size", "Shelf thickness, px", "Толщина полки, пикс."),
    _t("shelf-icon-size", SHELL, "shelf-icon-size", "Shelf icon size, px", "Размер значков полки, пикс."),
    _t("shelf-opacity", SHELL, "shelf-opacity", "Shelf opacity, %", "Непрозрачность полки, %"),
    _t("shelf-blur", SHELL, "shelf-blur", "Blur under the shelf", "Размытие под полкой"),
    _t("shelf-running-indicator", SHELL, "shelf-running-indicator", "Running app mark", "Отметка запущенных"),
    _t("shelf-hover-zoom", SHELL, "shelf-hover-zoom", "Zoom icon under the pointer", "Увеличение значка под указателем"),
    _t("show-date", SHELL, "show-date", "Date on the shelf", "Дата на полке"),
    _t("launcher-style", SHELL, "launcher-style", "Launcher style", "Вид лаунчера",
       aliases={"full": "fullscreen", "compact": "bubble"}),
    _t("launcher-columns", SHELL, "launcher-columns", "Launcher columns", "Колонок в лаунчере"),
    _t("launcher-icon-size", SHELL, "launcher-icon-size", "Launcher icon size, px", "Значки в лаунчере, пикс."),
    _t("launcher-labels", SHELL, "launcher-show-labels", "Labels under launcher icons", "Подписи в лаунчере"),
    _t("launcher-sort", SHELL, "launcher-sort", "Launcher app order", "Порядок в лаунчере"),
    _t("launcher-folders", SHELL, "launcher-arrange", "Arrange apps into folders", "Приложения по папкам"),
    _t("super-key", SHELL, "super-key-action", "What the Super key opens", "Что открывает Super"),
    _t("notification-position", SHELL, "notification-position", "Where notifications pop up",
       "Где всплывают уведомления"),
    _t("do-not-disturb", "org.gnome.desktop.notifications", "show-banners", "Do not disturb", "Не беспокоить",
       invert=True),
    _t("window-corners", SHELL, "window-corners", "Round window corners", "Скругление углов окон"),
    _t("window-corner-radius", SHELL, "window-corner-radius", "Window corner radius", "Радиус углов окон"),
    _t("window-animations", SHELL, "window-animations", "Window animations", "Анимации окон"),
    _t("minimize-genie", SHELL, "minimize-genie", "Genie minimize", "Сворачивание «джинном»"),
    _t("wobbly-windows", SHELL, "window-wobbly", "Wobbly windows", "Желейные окна"),
    _t("animation-speed", SHELL, "animation-speed", "Animation speed (1 = normal, 2 = slower)",
       "Скорость анимаций (1 — обычная, 2 — медленнее)"),
    _t("auto-tiling", SHELL, "auto-tile", "Auto-tiling", "Авто-тайлинг"),
    _t("snap-menu", SHELL, "snap-menu", "Layout menu on the maximize button", "Меню раскладок у «развернуть»"),
    _t("window-buttons", "org.gnome.desktop.wm.preferences", "button-layout", "Window buttons side",
       "Кнопки окна", aliases={"right": "appmenu:minimize,maximize,close", "left": "close,minimize,maximize:appmenu",
                               "close-only": "appmenu:close"}),
    _t("center-new-windows", "org.gnome.mutter", "center-new-windows", "Open windows in the center",
       "Новые окна по центру"),
    _t("desktop-icons", SHELL, "desktop-icons", "Icons on the desktop", "Значки на рабочем столе"),
    _t("edge-panel", SHELL, "edge-panel", "Edge panel on the right", "Боковая панель справа"),
    _t("tablet-mode", SHELL, "tablet-mode", "Tablet mode", "Режим планшета"),
    _t("shake-to-find", SHELL, "shake-to-find", "Shake to find the pointer", "Встряхнуть, чтобы найти указатель"),
    _t("clock-format", IFACE, "clock-format", "Clock format", "Формат часов",
       aliases={"12": "12h", "24": "24h"}),
    _t("clock-seconds", IFACE, "clock-show-seconds", "Seconds on the clock", "Секунды на часах"),
    _t("battery-percentage", IFACE, "show-battery-percentage", "Battery percentage", "Процент заряда"),
    _t("lock-clock-style", SHELL, "lock-clock-style", "Lock screen clock", "Часы на экране блокировки"),
    _t("lock-message", SHELL, "lock-message", "Message on the lock screen", "Надпись на экране блокировки"),
    _t("mouse-speed", "org.gnome.desktop.peripherals.mouse", "speed", "Mouse speed (-1 slow — 1 fast)",
       "Скорость мыши (-1 медленно — 1 быстро)"),
    _t("tap-to-click", "org.gnome.desktop.peripherals.touchpad", "tap-to-click", "Tap to click", "Касание — щелчок"),
    _t("natural-scrolling", "org.gnome.desktop.peripherals.touchpad", "natural-scroll", "Natural scrolling",
       "Естественная прокрутка"),
    _t("touchpad-gestures", SHELL, "touchpad-gestures", "Four-finger gestures", "Жесты четырьмя пальцами"),
)}

_TRUE = {"true", "on", "yes", "1", "да", "вкл", "включить", "enable", "enabled"}
_FALSE = {"false", "off", "no", "0", "нет", "выкл", "выключить", "disable", "disabled"}

_settings_cache: dict[str, Gio.Settings | None] = {}


def _settings(schema_id: str) -> Gio.Settings | None:
    if schema_id not in _settings_cache:
        source = Gio.SettingsSchemaSource.get_default()
        schema = source.lookup(schema_id, True) if source else None
        _settings_cache[schema_id] = Gio.Settings(settings_schema=schema) if schema else None
    return _settings_cache[schema_id]


def _schema_key(tweak: Tweak) -> Gio.SettingsSchemaKey | None:
    settings = _settings(tweak.schema)
    if settings is None or not settings.props.settings_schema.has_key(tweak.key):
        return None
    return settings.props.settings_schema.get_key(tweak.key)


def available() -> list[Tweak]:
    """Настройки из списка, которые есть на этом компьютере."""
    return [t for t in CATALOG.values() if _schema_key(t) is not None]


def _choices(key: Gio.SettingsSchemaKey) -> list[str] | None:
    kind, values = key.get_range().unpack()
    return list(values) if kind == "enum" else None


def _range(tweak: Tweak, key: Gio.SettingsSchemaKey) -> tuple | None:
    kind, values = key.get_range().unpack()
    if kind == "range":
        return tuple(values)
    return tweak.limits


def wallpaper_names() -> list[str]:
    try:
        return sorted(os.path.splitext(n)[0] for n in os.listdir(WALLPAPERS)
                      if n.lower().endswith((".jpg", ".jpeg", ".png", ".svg", ".webp")))
    except OSError:
        return []


def _shown(tweak: Tweak, value) -> str:
    """Значение ключа в виде для человека и ИИ."""
    if tweak.name == "wallpaper":
        path = GLib.filename_from_uri(value)[0] if str(value).startswith("file://") else str(value)
        return os.path.splitext(os.path.basename(path))[0] if path.startswith(WALLPAPERS) else path
    if tweak.invert and isinstance(value, bool):
        value = not value
    for alias, real in tweak.aliases.items():
        if real == value and not alias.isdigit() and alias not in _TRUE | _FALSE:
            return alias
    if isinstance(value, bool):
        return "on" if value else "off"
    if isinstance(value, float):
        return f"{value:g}"
    return str(value)


def current(tweak: Tweak):
    settings = _settings(tweak.schema)
    return settings.get_value(tweak.key).unpack() if settings else None


def catalog_text(ru: bool) -> str:
    """Список настроек для подсказки ИИ: имя, что это, какие значения, текущее."""
    lines = []
    for tweak in available():
        key = _schema_key(tweak)
        kind = key.get_value_type().dup_string()
        choices = _choices(key)
        if tweak.name == "wallpaper":
            names = wallpaper_names()
            values = "|".join(names[:40]) + ("|…" if len(names) > 40 else "") + ("|/path/to/image" if names else "")
        elif tweak.aliases and choices:
            values = "|".join(a for a in tweak.aliases if not a.isdigit() and a not in _TRUE | _FALSE) or "|".join(choices)
        elif choices:
            values = "|".join(choices)
        elif tweak.aliases:
            values = "|".join(a for a in tweak.aliases if a not in _TRUE | _FALSE)
        elif kind == "b":
            values = "on|off"
        elif kind in ("i", "u", "d"):
            limits = _range(tweak, key)
            values = f"{limits[0]:g}…{limits[1]:g}" if limits else ("number" if kind != "d" else "decimal")
        elif tweak.color:
            values = "#rrggbb"
        else:
            values = "text"
        now = _shown(tweak, current(tweak))
        lines.append(f"- {tweak.name}: {tweak.label(ru)} [{values}] ({'сейчас' if ru else 'now'}: {now})")
    return "\n".join(lines)


def preamble(ru: bool) -> str:
    """Вводная для чата провайдера: как предлагать изменения."""
    if ru:
        head = ("Ты помогаешь настроить рабочий стол HypeDE на моём компьютере. Если нужно что-то изменить, "
                "ответь коротко и добавь блок кода JSON с ключом \"hypede\", а внутри — \"set\" с парами "
                "имя настройки и новое значение, например: {\"hypede\": {\"set\": {\"shelf-position\": \"left\"}}}. "
                "HypeDE покажет под блоком кнопку «Применить», и я подтвержу изменения. Бери только имена и "
                "значения из списка ниже; если подходящей настройки нет, так и скажи. Список:")
        tail = "Моя просьба: "
    else:
        head = ("You help me customize the HypeDE desktop on my computer. To change something, answer briefly "
                "and add a JSON code block with the key \"hypede\" holding \"set\" with setting names and new "
                "values, for example: {\"hypede\": {\"set\": {\"shelf-position\": \"left\"}}}. HypeDE shows an "
                "Apply button under the block and I confirm the changes. Use only names and values from the list "
                "below; if nothing fits, say so. List:")
        tail = "My request: "
    return f"{head}\n{catalog_text(ru)}\n\n{tail}"


# Проверка

@dataclass
class Change:
    tweak: Tweak
    old: GLib.Variant
    new: GLib.Variant
    # Для обоев — второй ключ
    extra: list = field(default_factory=list)

    def describe(self, ru: bool) -> str:
        return f"{self.tweak.label(ru)}: {_shown(self.tweak, self.old.unpack())} → {_shown(self.tweak, self.new.unpack())}"


class TweakError(ValueError):
    pass


def _coerce(tweak: Tweak, key: Gio.SettingsSchemaKey, value) -> GLib.Variant:
    kind = key.get_value_type().dup_string()
    if kind == "s" and isinstance(value, bool):
        value = "on" if value else "off"
    if isinstance(value, str):
        text = value.strip()
        alias = tweak.aliases.get(text.lower())
        if alias is not None:
            value = alias
            text = alias
    else:
        text = None
    if kind == "b":
        if isinstance(value, str):
            low = value.strip().lower()
            if low in _TRUE:
                value = True
            elif low in _FALSE:
                value = False
            else:
                raise TweakError(f"{tweak.name}: expected on or off, got “{value}”")
        if not isinstance(value, bool):
            raise TweakError(f"{tweak.name}: expected on or off")
        if tweak.invert:
            value = not value
        variant = GLib.Variant("b", value)
    elif kind in ("i", "u"):
        try:
            number = int(round(float(value)))
        except (TypeError, ValueError):
            raise TweakError(f"{tweak.name}: expected a number") from None
        limits = _range(tweak, key)
        if limits and not limits[0] <= number <= limits[1]:
            raise TweakError(f"{tweak.name}: {number} is outside {limits[0]:g}…{limits[1]:g}")
        variant = GLib.Variant(kind, number)
    elif kind == "d":
        try:
            number = float(value)
        except (TypeError, ValueError):
            raise TweakError(f"{tweak.name}: expected a number") from None
        limits = _range(tweak, key)
        if limits and not limits[0] <= number <= limits[1]:
            raise TweakError(f"{tweak.name}: {number:g} is outside {limits[0]:g}…{limits[1]:g}")
        variant = GLib.Variant("d", number)
    elif kind == "s":
        if not isinstance(value, str):
            raise TweakError(f"{tweak.name}: expected text")
        if tweak.color and value and not re.fullmatch(r"#[0-9a-fA-F]{6}", value):
            raise TweakError(f"{tweak.name}: expected a color like #3b82f6")
        if len(value) > 200:
            raise TweakError(f"{tweak.name}: the text is too long")
        variant = GLib.Variant("s", value)
    else:
        raise TweakError(f"{tweak.name}: this setting cannot be changed by the assistant")
    if not key.range_check(variant):
        choices = _choices(key)
        hint = f" ({'|'.join(choices)})" if choices else ""
        raise TweakError(f"{tweak.name}: “{text if text is not None else value}” is not allowed{hint}")
    return variant


def _wallpaper_uri(value) -> str:
    if not isinstance(value, str) or not value.strip():
        raise TweakError("wallpaper: expected a file or a wallpaper name")
    value = value.strip()
    if value.startswith("file://"):
        value = GLib.filename_from_uri(value)[0]
    path = os.path.expanduser(value)
    if not os.path.isabs(path):
        names = {n.lower(): n for n in os.listdir(WALLPAPERS)} if os.path.isdir(WALLPAPERS) else {}
        match = next((names[n] for n in names if os.path.splitext(n)[0] == value.lower() or n == value.lower()), None)
        if match is None:
            raise TweakError(f"wallpaper: no HypeDE wallpaper called “{value}”")
        path = os.path.join(WALLPAPERS, match)
    if not os.path.isfile(path) or not path.lower().endswith((".jpg", ".jpeg", ".png", ".svg", ".webp", ".xml")):
        raise TweakError(f"wallpaper: “{value}” is not an image")
    return GLib.filename_to_uri(path, None)


def proposal_from(data) -> dict:
    """{"hypede": {"set": {...}}}, {"set": {...}} или просто {...} → словарь."""
    if isinstance(data, str):
        data = json.loads(data)
    if isinstance(data, dict) and "hypede" in data:
        data = data["hypede"]
    if isinstance(data, dict) and "set" in data:
        data = data["set"]
    if not isinstance(data, dict):
        raise TweakError("expected {\"set\": {name: value}}")
    return data


def validate(proposal: dict) -> tuple[list[Change], list[str]]:
    """Изменения, которые можно применить, и ошибки по остальным."""
    changes, errors = [], []
    for name, value in list(proposal.items())[:30]:
        tweak = CATALOG.get(str(name))
        key = _schema_key(tweak) if tweak else None
        if key is None:
            errors.append(f"{name}: unknown setting")
            continue
        settings = _settings(tweak.schema)
        try:
            if tweak.name == "wallpaper":
                uri = _wallpaper_uri(value)
                new = GLib.Variant("s", uri)
                extra = []
                if settings.props.settings_schema.has_key("picture-uri-dark"):
                    extra.append(("picture-uri-dark", settings.get_value("picture-uri-dark"), new))
                change = Change(tweak, settings.get_value(tweak.key), new, extra)
            else:
                change = Change(tweak, settings.get_value(tweak.key), _coerce(tweak, key, value))
        except TweakError as error:
            errors.append(str(error))
            continue
        if not change.new.equal(change.old) or any(not n.equal(o) for _k, o, n in change.extra):
            changes.append(change)
    return changes, errors


def apply(changes: list[Change]) -> list[tuple[str, str, GLib.Variant]]:
    """Применить; возвращает, что вернуть для «Отменить»."""
    undo = []
    for change in changes:
        settings = _settings(change.tweak.schema)
        undo.append((change.tweak.schema, change.tweak.key, change.old))
        settings.set_value(change.tweak.key, change.new)
        for key, old, new in change.extra:
            undo.append((change.tweak.schema, key, old))
            settings.set_value(key, new)
    Gio.Settings.sync()
    return undo


def revert(undo: list[tuple[str, str, GLib.Variant]]) -> None:
    for schema, key, old in reversed(undo):
        settings = _settings(schema)
        if settings is not None:
            settings.set_value(key, old)
    Gio.Settings.sync()


# Частые просьбы без ИИ

_OFF = re.compile(r"\b(выключ|отключ|убер|убра|скро|спрят|не\s+показ|не\s+нуж|без\b|turn\s+off|switch\s+off|disable|"
                  r"hide|remove|no\s+more|stop|deactivate)", re.I)
_COLORS = {
    "blue": ("син", "голуб", "blue"), "teal": ("бирюз", "teal", "cyan"), "green": ("зел", "green"),
    "yellow": ("жёлт", "желт", "yellow"), "orange": ("оранж", "orange"), "red": ("красн", "red"),
    "pink": ("розов", "pink"), "purple": ("фиолет", "сирен", "purple", "violet"), "slate": ("сер", "slate", "grey", "gray"),
}
_SIDES = {"left": ("слева", "влево", "левый", "левом", "налево", "left"),
          "right": ("справа", "вправо", "правый", "правом", "направо", "right"),
          "top": ("сверху", "вверх", "наверх", "верх", "top"),
          "bottom": ("снизу", "вниз", "низ", "bottom")}


def _number(text: str) -> float | None:
    match = re.search(r"(-?\d+(?:[.,]\d+)?)", text)
    return float(match.group(1).replace(",", ".")) if match else None


def interpret(text: str) -> dict:
    """Частые просьбы на русском и английском → {имя."""
    t = " " + text.lower().replace("ё", "е") + " "
    off = bool(_OFF.search(t))
    on = not off
    result: dict = {}

    def has(*words):
        return any(w in t for w in words)

    if has("темн", "dark mode", "dark theme", "dark style", "night mode") and not has("ночной свет", "night light"):
        result["dark-style"] = "light" if off else "dark"
    elif has("светл", "light theme", "light mode", "light style"):
        result["dark-style"] = "light"
    if has("ночной свет", "ночного света", "ночник", "night light", "night-light"):
        result["night-light"] = on
    if has("акцент", "accent", "цвет интерфейса", "цвет системы"):
        for color, words in _COLORS.items():
            if has(*words):
                result["accent-color"] = color
                break
    if has("полк", "shelf", "dock", "док", "панел", "taskbar"):
        for side, words in _SIDES.items():
            if has(*words):
                result["shelf-position"] = side
                break
        if has("скрыва", "скрой", "скрыть", "прята", "прячь", "спряч", "автоскры", "autohide", "auto-hide",
               "auto hide", "hide"):
            result["shelf-autohide"] = not has("не скрыва", "не скрывай", "не прята", "не прячь", "всегда показ",
                                               "always show", "don't hide", "do not hide", "stop hiding")
        if has("плаваю", "floating", "как в mac", "like mac", "как у mac"):
            result["shelf-style"] = "floating"
        elif has("во всю ширину", "на всю ширину", "full width", "full-width"):
            result["shelf-style"] = "full"
        if has("по центру", "в центре", "center", "centre"):
            result["shelf-alignment"] = "center"
        elif has("в начале", "с краю", "start"):
            result["shelf-alignment"] = "start"
        number = _number(t)
        if number is not None and has("размер", "толщ", "высот", "size", "height", "thick"):
            result["shelf-icon-size" if has("значк", "icon") else "shelf-size"] = number
        if has("прозрачн", "transparen", "opacity"):
            if number is not None:
                result["shelf-opacity"] = number
    if has("жидк", "liquid glass", "стекл"):
        result["liquid-glass"] = on
    if has("легкий режим", "легкого режима", "lite mode"):
        result["lite-mode"] = on
    if has("снег", "snow"):
        result["snow"] = "never" if off else "always"
    if has("анимац", "animation") and not has("окон", "window", "скорост", "speed"):
        result["animations"] = on
    if has("желейн", "wobbly"):
        result["wobbly-windows"] = on
    if has("джинн", "genie"):
        result["minimize-genie"] = on
    if has("секунд", "seconds"):
        result["clock-seconds"] = on
    if re.search(r"\b12\s*(-?\s*час|h\b|hour)", t):
        result["clock-format"] = "12h"
    elif re.search(r"\b24\s*(-?\s*час|h\b|hour)", t):
        result["clock-format"] = "24h"
    if has("процент", "percent") and has("батар", "заряд", "battery"):
        result["battery-percentage"] = on
    if has("не беспокоить", "do not disturb", "dnd"):
        result["do-not-disturb"] = on
    if has("шрифт", "текст", "font", "text size", "text bigger", "text smaller") and \
            has("крупн", "больш", "увелич", "мельч", "меньш", "уменьш", "bigger", "larger", "smaller",
                "обычн", "normal", "размер", "size"):
        number = _number(t)
        if number is not None and 0.5 <= number <= 3:
            result["text-scale"] = number
        elif has("мельч", "меньш", "уменьш", "smaller"):
            result["text-scale"] = 0.9
        elif has("обычн", "normal"):
            result["text-scale"] = 1.0
        else:
            result["text-scale"] = 1.25
    if has("лаунчер", "launcher", "меню приложений", "app menu"):
        if has("на весь экран", "во весь экран", "полноэкран", "fullscreen", "full screen"):
            result["launcher-style"] = "fullscreen"
        elif has("компакт", "пузыр", "маленьк", "compact", "bubble", "small"):
            result["launcher-style"] = "bubble"
    if has("значк", "icons") and has("рабочем столе", "рабочий стол", "desktop") and not has("размер", "size"):
        result["desktop-icons"] = on
    if has("кнопк", "buttons") and has("окн", "window"):
        if has(*_SIDES["left"], "как в mac", "like mac", "macos"):
            result["window-buttons"] = "left"
        elif has(*_SIDES["right"]):
            result["window-buttons"] = "right"
    if has("скругл", "rounded corner", "round corner", "corners") and has("окон", "окна", "window"):
        number = _number(t)
        if number is not None:
            result["window-corner-radius"] = number
        else:
            result["window-corners"] = on
    if has("тайлинг", "tiling"):
        result["auto-tiling"] = on
    if has("естественн", "natural scroll"):
        result["natural-scrolling"] = on
    if has("касани", "тап", "tap to click", "tap-to-click"):
        result["tap-to-click"] = on
    if has("режим планшета", "tablet mode"):
        result["tablet-mode"] = "off" if off else "on"
    if has("обои", "wallpaper", "фон рабочего"):
        names = wallpaper_names()
        for name in names:
            plain = name.lower().replace("-", " ")
            if plain in t or name.lower() in t:
                result["wallpaper"] = name
                break
    return result
