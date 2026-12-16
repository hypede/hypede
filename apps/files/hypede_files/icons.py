"""Значки файлов."""

from __future__ import annotations

import os

from gi.repository import Adw, Gdk, Gio, GLib, Graphene, Gsk, Gtk, Pango

from .filetypes import CATEGORIES, classify, extension_label

# Общие значки, которые хуже нашей плитки
_GENERIC = {
    "application-x-generic", "text-x-generic", "unknown", "application-octet-stream",
    "text-plain", "text-x-preview", "x-office-document", "application-x-executable",
    "text-x-script", "package-x-generic", "image-x-generic", "audio-x-generic", "video-x-generic",
    "font-x-generic", "x-office-spreadsheet", "x-office-presentation", "text-html",
}

_cache: dict[tuple, Gdk.Paintable] = {}
_MAX_CACHE = 300


def _rgba(spec: str, alpha: float = 1.0) -> Gdk.RGBA:
    color = Gdk.RGBA()
    color.parse(spec)
    color.alpha = alpha
    return color


def _point(x: float, y: float) -> Graphene.Point:
    point = Graphene.Point()
    point.x, point.y = x, y
    return point


def is_dark() -> bool:
    return Adw.StyleManager.get_default().get_dark()


def category_of(info: Gio.FileInfo) -> str:
    return classify(info.get_content_type(), info.get_display_name() or info.get_name() or "")


def themed_icon(widget: Gtk.Widget, info: Gio.FileInfo, symbolic: bool = False) -> Gio.Icon | None:
    """Самый точный значок темы для файла или None, если есть только общий."""
    icon = info.get_symbolic_icon() if symbolic else info.get_icon()
    if not isinstance(icon, Gio.ThemedIcon):
        return icon
    theme = Gtk.IconTheme.get_for_display(widget.get_display())
    for name in icon.get_names():
        base = name.removesuffix("-symbolic")
        if base in _GENERIC:
            continue
        if theme.has_icon(name):
            return Gio.ThemedIcon.new(name)
    return None


def _ensure_glyphs(theme: Gtk.IconTheme) -> None:
    if getattr(theme, "_hypede_glyphs", False):
        return
    theme._hypede_glyphs = True
    if not theme.has_icon("hypede-filetype-unknown-symbolic"):
        for base in GLib.get_system_data_dirs():
            path = os.path.join(base, "icons", "HypeDE", "symbolic")
            if os.path.isdir(path):
                theme.add_search_path(path)
                break


def file_tile(widget: Gtk.Widget, category: str, label: str | None, size: int) -> Gdk.Paintable:
    """Плитка типа файла размером size×size логических пикселей."""
    scale = widget.get_scale_factor()
    dark = is_dark()
    key = (category, label if size >= 64 else None, size, scale, dark)
    cached = _cache.get(key)
    if cached is not None:
        return cached

    glyph_name, light, dark_color = CATEGORIES.get(category, CATEGORIES["unknown"])
    color = _rgba(dark_color if dark else light)
    snapshot = Gtk.Snapshot()
    theme = Gtk.IconTheme.get_for_display(widget.get_display())
    _ensure_glyphs(theme)

    if size < 32:
        _glyph(snapshot, theme, glyph_name, 0, 0, size, scale, color)
    else:
        tile = round(size * 0.9)
        offset = (size - tile) / 2
        rect = Graphene.Rect().init(offset, offset, tile, tile)
        rounded = Gsk.RoundedRect()
        rounded.init_from_rect(rect, tile * 0.24)
        snapshot.push_rounded_clip(rounded)
        snapshot.append_color(_rgba(dark_color if dark else light, 0.26 if dark else 0.14), rect)
        snapshot.pop()

        show_label = label is not None and size >= 64
        glyph = round(tile * (0.46 if show_label else 0.54))
        gx = offset + (tile - glyph) / 2
        gy = offset + (tile * 0.40 - glyph / 2 if show_label else (tile - glyph) / 2)
        _glyph(snapshot, theme, glyph_name, gx, gy, glyph, scale, color)

        if show_label:
            layout = widget.create_pango_layout(label)
            font = Pango.FontDescription.from_string("Sans Bold")
            font.set_absolute_size(max(9.0, tile * 0.16) * Pango.SCALE)
            layout.set_font_description(font)
            width, height = layout.get_pixel_size()
            snapshot.save()
            snapshot.translate(_point(offset + (tile - width) / 2, offset + tile * 0.76 - height / 2))
            snapshot.append_layout(layout, color)
            snapshot.restore()

    paintable = snapshot.to_paintable(Graphene.Size().init(size, size))
    if len(_cache) >= _MAX_CACHE:
        _cache.clear()
    _cache[key] = paintable
    return paintable


def _glyph(snapshot: Gtk.Snapshot, theme: Gtk.IconTheme, name: str, x: float, y: float, size: int,
           scale: int, color: Gdk.RGBA) -> None:
    icon = theme.lookup_icon(f"hypede-filetype-{name}-symbolic", ["text-x-generic-symbolic"], size, scale,
                             Gtk.TextDirection.NONE, Gtk.IconLookupFlags.FORCE_SYMBOLIC)
    snapshot.save()
    snapshot.translate(_point(x, y))
    icon.snapshot_symbolic(snapshot, size, size, [color])
    snapshot.restore()


def set_file_icon(image: Gtk.Image, info: Gio.FileInfo, size: int, is_folder: bool) -> None:
    """Значок файла в Gtk.Image."""
    image.set_pixel_size(size)
    if is_folder:
        icon = info.get_icon() if size >= 32 else (info.get_symbolic_icon() or info.get_icon())
        image.set_from_gicon(icon)
        return
    category = category_of(info)
    if category == "unknown":
        icon = themed_icon(image, info, symbolic=size < 32)
        if icon is not None:
            image.set_from_gicon(icon)
            return
    image.set_from_paintable(file_tile(image, category, extension_label(info.get_display_name() or ""), size))


def clear_cache() -> None:
    _cache.clear()
