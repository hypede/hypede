"""Студия тем HypeDE: тема по полочкам, со звуками, значками и стилями оболочки."""

from __future__ import annotations

import gettext
import os
import shutil
import subprocess
import sys
import tempfile
import threading
from pathlib import Path

import gi

gi.require_version("Gtk", "4.0")
gi.require_version("Adw", "1")
gi.require_version("Gdk", "4.0")
gi.require_version("GdkPixbuf", "2.0")

from gi.repository import Adw, Gdk, GdkPixbuf, Gio, GLib, Gtk, Pango  # noqa: E402

from . import look, model, publish  # noqa: E402
from .model import ht  # noqa: E402

APP_ID = "dev.hypede.ThemeStudio"
_ = gettext.gettext


def N_(text):
    """Строка для перевода: переводится при показе, а не при импорте."""
    return text


GROUPS = {
    "colors": (N_("Colors"), "applications-graphics-symbolic"),
    "wallpaper": (N_("Wallpaper"), "preferences-desktop-wallpaper-symbolic"),
    "shelf": (N_("Shelf"), "view-app-grid-symbolic"),
    "launcher": (N_("Launcher"), "view-grid-symbolic"),
    "desktop": (N_("Desktop"), "user-desktop-symbolic"),
    "windows": (N_("Windows"), "window-new-symbolic"),
    "lockscreen": (N_("The lock screen"), "system-lock-screen-symbolic"),
    "fonts": (N_("Fonts"), "font-x-generic-symbolic"),
    "icons": (N_("Icon and cursor themes"), "preferences-desktop-appearance-symbolic"),
    "sounds": (N_("Sound theme"), "audio-volume-high-symbolic"),
}

LABELS = {
    ("colors", "scheme"): N_("Style"), ("colors", "accent"): N_("Accent color"),
    ("colors", "gnome-accent"): N_("Accent for apps"), ("colors", "shelf"): N_("Shelf color"),
    ("colors", "menus"): N_("Launcher and menu color"),
    ("wallpaper", "light"): N_("Light wallpaper"), ("wallpaper", "dark"): N_("Dark wallpaper"),
    ("wallpaper", "fit"): N_("Fit"), ("wallpaper", "color"): N_("Background color"),
    ("wallpaper", "live"): N_("Live wallpaper"), ("wallpaper", "live-speed"): N_("Live wallpaper speed"),
    ("shelf", "position"): N_("Position"), ("shelf", "alignment"): N_("App position"), ("shelf", "style"): N_("Style"),
    ("shelf", "size"): N_("Shelf size"), ("shelf", "icon-size"): N_("Icon size"), ("shelf", "opacity"): N_("Opacity"),
    ("shelf", "blur"): N_("Blur"), ("shelf", "indicator"): N_("Running app indicator"),
    ("shelf", "hover-zoom"): N_("Magnify icon under pointer"), ("shelf", "show-date"): N_("Show date"),
    ("launcher", "style"): N_("Style"), ("launcher", "columns"): N_("Apps per row"),
    ("launcher", "icon-size"): N_("Icon size"), ("launcher", "labels"): N_("App names under icons"),
    ("launcher", "opacity"): N_("Opacity"), ("launcher", "blur"): N_("Blur"),
    ("desktop", "icons"): N_("Icons on the desktop"), ("desktop", "icon-size"): N_("Icon size"),
    ("desktop", "show-home"): N_("Home folder"), ("desktop", "show-trash"): N_("Trash"),
    ("windows", "corner-radius"): N_("Corner radius of menus"), ("windows", "rounded-windows"): N_("Round window corners"),
    ("windows", "window-radius"): N_("Window corner radius"), ("windows", "animations"): N_("Window animations"),
    ("windows", "animation-speed"): N_("Animation speed"), ("windows", "genie"): N_("Genie minimize"),
    ("windows", "jelly"): N_("Jelly windows"), ("windows", "buttons"): N_("Title bar buttons"),
    ("windows", "notifications"): N_("Notifications"), ("windows", "greeting"): N_("Greeting"),
    ("lockscreen", "style"): N_("Style"), ("lockscreen", "clock"): N_("Clock"),
    ("lockscreen", "clock-color"): N_("Clock color"), ("lockscreen", "clock-size"): N_("Clock size"),
    ("lockscreen", "message"): N_("Message"), ("lockscreen", "wallpaper"): N_("Wallpaper"),
    ("lockscreen", "blur"): N_("Wallpaper blur"), ("lockscreen", "dim"): N_("Wallpaper dimming"),
    ("lockscreen", "waves"): N_("Waves when locking"), ("lockscreen", "cards"): N_("Cards"),
    ("fonts", "interface"): N_("Interface"), ("fonts", "documents"): N_("Documents"),
    ("fonts", "monospace"): N_("Monospace"),
    ("icons", "theme"): N_("Icons"), ("icons", "cursor"): N_("Cursor"), ("icons", "cursor-size"): N_("Cursor size"),
    ("sounds", "theme"): N_("Sound theme"),
}

CHOICES = {
    "default": N_("System default"), "prefer-dark": N_("Dark"), "prefer-light": N_("Light"),
    "bottom": N_("Bottom"), "top": N_("Top"), "left": N_("Left"), "right": N_("Right"),
    "center": N_("Centered"), "start": N_("At the start"), "full": N_("Full width"), "floating": N_("Floating"),
    "bubble": N_("Bubble"), "fullscreen": N_("Full screen"), "dot": N_("Dot"), "line": N_("Line"), "none": N_("None"),
    "hypede": "HypeDE", "gnome": "GNOME", "chromeos": "Chrome OS",
    "digital": N_("Digital"), "stacked": N_("Stacked"), "analog": N_("Analog"),
    "bottom-right": N_("Bottom right"), "top-right": N_("Top right"), "top-center": N_("Top center"),
    "": N_("Off"), "hypede:waves": N_("Waves"), "hypede:aurora": N_("Aurora"), "hypede:bokeh": N_("Bokeh"),
    "hypede:mesh": N_("Mesh"),
    "appmenu:minimize,maximize,close": N_("Minimize, maximize, close"), "appmenu:close": N_("Close only"),
    ":close": N_("Close only, no app menu"), "close,minimize,maximize:": N_("On the left, like macOS"),
}

SOUNDS = {
    "desktop-login": N_("Signing in"), "desktop-logout": N_("Signing out"), "message-new-instant": N_("New message"),
    "bell": N_("Bell"), "dialog-information": N_("Information"), "dialog-warning": N_("Warning"),
    "dialog-error": N_("Error"), "complete": N_("Done"), "device-added": N_("Device connected"),
    "device-removed": N_("Device removed"), "audio-volume-change": N_("Volume change"),
    "screen-capture": N_("Screenshot"), "trash-empty": N_("Empty trash"), "power-plug": N_("Charger connected"),
    "power-unplug": N_("Charger removed"), "battery-low": N_("Low battery"),
    "network-connectivity-established": N_("Online"), "network-connectivity-lost": N_("Offline"),
}

SNIPPETS = [
    (N_("Shelf"), "#panel.hypede-shelf {\n  background-color: rgba(20, 24, 36, 0.9);\n}\n"
                 ".hypede-shelf-item:hover {\n  background-color: rgba(255, 255, 255, 0.12);\n}\n"),
    (N_("Launcher"), ".hypede-launcher-app {\n  border-radius: 16px;\n}\n"
                    ".hypede-launcher-app:hover {\n  background-color: rgba(255, 255, 255, 0.1);\n}\n"),
    (N_("Full-screen launcher"), ".hypede-launcher-menu.fullscreen .popup-menu-content {\n"
                                "  background-color: rgba(10, 14, 26, 0.95);\n}\n"),
    (N_("Quick settings"), ".quick-settings {\n  border-radius: 28px;\n}\n.quick-toggle {\n  border-radius: 999px;\n}\n"),
    (N_("Menus and calendar"), ".popup-menu-content, .datemenu-popover {\n  background-color: rgba(30, 30, 40, 0.95);\n}\n"),
    (N_("Notifications"), "#notification-container .message {\n  border-radius: 20px;\n}\n"),
]

CSS = """
.studio-preview { border-radius: 18px; }
.studio-size { font-feature-settings: "tnum"; }
.studio-css { font-family: monospace; font-size: 11pt; padding: 12px; }
"""


def rgba_hex(rgba):
    return "#{:02x}{:02x}{:02x}".format(*(round(c * 255) for c in (rgba.red, rgba.green, rgba.blue)))


def texture(raw, size):
    """Картинка из байтов, вписанная в size×size, или None."""
    if not raw:
        return None
    try:
        loader = GdkPixbuf.PixbufLoader()
        loader.set_size(size, size) if raw.lstrip()[:4] in (b"<svg", b"<?xm") else None
        loader.write(raw)
        loader.close()
        pixbuf = loader.get_pixbuf()
        scale = size / max(pixbuf.get_width(), pixbuf.get_height())
        if scale < 1:
            pixbuf = pixbuf.scale_simple(max(1, int(pixbuf.get_width() * scale)),
                                         max(1, int(pixbuf.get_height() * scale)), GdkPixbuf.InterpType.BILINEAR)
        return Gdk.Texture.new_for_pixbuf(pixbuf)
    except GLib.Error:
        return None


def human(size):
    return f"{size / 1024:.0f} KB" if size < 1024 * 1024 else f"{size / 1048576:.1f} MB"


class Preview(Gtk.DrawingArea):
    """Рабочий стол темы в миниатюре: обои, полка, лаунчер, акцент."""

    def __init__(self, window):
        super().__init__(content_height=220, hexpand=True, css_classes=["studio-preview"])
        self.window = window
        self._wall = None
        self._key = None
        self.set_draw_func(self._draw)

    def refresh(self):
        doc = self.window.doc
        dark = doc.theme.get("colors", {}).get("scheme") == "prefer-dark"
        wall = (doc.theme.get("wallpaper") or {}).get("dark" if dark else "light")
        if wall != self._key:
            self._key = wall
            raw = doc.media_bytes(wall)
            try:
                self._wall = GdkPixbuf.Pixbuf.new_from_stream_at_scale(
                    Gio.MemoryInputStream.new_from_bytes(GLib.Bytes.new(raw)), 640, -1, True, None) if raw else None
            except GLib.Error:
                self._wall = None
        self.queue_draw()

    def _color(self, value, fallback):
        rgba = Gdk.RGBA()
        return rgba if isinstance(value, str) and value and rgba.parse(value) else fallback

    def _draw(self, _area, cr, w, h):
        doc = self.window.doc.theme
        colors = doc.get("colors") or {}
        dark = colors.get("scheme") == "prefer-dark"
        cr.save()
        radius = 18
        cr.new_sub_path()
        for x, y, a in ((w - radius, radius, -1.5708), (w - radius, h - radius, 0), (radius, h - radius, 1.5708),
                        (radius, radius, 3.1416)):
            cr.arc(x, y, radius, a, a + 1.5708)
        cr.close_path()
        cr.clip()
        if self._wall:
            cr.save()
            scale = max(w / self._wall.get_width(), h / self._wall.get_height())
            cr.scale(scale, scale)
            Gdk.cairo_set_source_pixbuf(cr, self._wall, 0, 0)
            cr.paint()
            cr.restore()
        else:
            cr.set_source_rgb(*((0.11, 0.12, 0.14) if dark else (0.91, 0.93, 0.96)))
            cr.paint()
        default_bar = Gdk.RGBA()
        default_bar.parse("#121315" if dark else "#f2f4f8")
        bar = self._color(colors.get("shelf"), default_bar)
        menus = self._color(colors.get("menus"), bar)
        accent = self._color(colors.get("accent"), self._color("#1a73e8", bar))
        # Лаунчер
        full = (doc.get("launcher") or {}).get("style") == "fullscreen"
        lx, ly, lw, lh = (0, 0, w, h) if full else (24, h * 0.18, w * 0.42, h * 0.56)
        cr.set_source_rgba(menus.red, menus.green, menus.blue, 0.9)
        cr.rectangle(lx, ly, lw, lh)
        cr.fill()
        cols = (doc.get("launcher") or {}).get("columns", 5)
        dot = min(lw / (cols * 2.2), 16)
        for i in range(cols * 2):
            cx = lx + 18 + (i % cols) * dot * 2 + dot
            cy = ly + 36 + (i // cols) * dot * 2.4 + dot
            light = (menus.red + menus.green + menus.blue) / 3 > 0.5
            if i == 0:
                cr.set_source_rgb(accent.red, accent.green, accent.blue)
            else:
                cr.set_source_rgba(*((0, 0, 0, 0.18) if light else (1, 1, 1, 0.25)))
            cr.arc(cx, cy, dot * 0.7, 0, 6.2832)
            cr.fill()
        shelf = doc.get("shelf") or {}
        opacity = shelf.get("opacity", 80) / 100
        position = shelf.get("position", "bottom")
        size = 26
        rect = {"bottom": (0, h - size, w, size), "top": (0, 0, w, size),
                "left": (0, 0, size, h), "right": (w - size, 0, size, h)}[position]
        cr.set_source_rgba(bar.red, bar.green, bar.blue, opacity)
        cr.rectangle(*rect)
        cr.fill()
        cr.restore()


class FieldRow(Adw.ActionRow):
    """Поле темы с флажком «тема задаёт это поле»."""

    def __init__(self, window, field):
        super().__init__(title=_(LABELS.get((field.group, field.name), field.name)))
        self.window, self.field = window, field
        doc = window.doc
        self.check = Gtk.CheckButton(valign=Gtk.Align.CENTER, active=doc.has(field),
                                     tooltip_text=_("The theme changes this setting"))
        self.add_prefix(self.check)
        self.control = self._build(doc.get(field) if doc.has(field) else field.default())
        self.control.set_valign(Gtk.Align.CENTER)
        self.add_suffix(self.control)
        self.control.set_sensitive(self.check.get_active())
        self.check.connect("toggled", self._toggled)
        self._sync_subtitle()

    def _build(self, value):
        f = self.field
        if f.kind == "bool":
            w = Gtk.Switch(active=bool(value))
            w.connect("notify::active", lambda s, _p: self._store(s.get_active()))
        elif f.kind in ("choice", "installed"):
            values = f.choices if f.kind == "choice" else model.installed(model.THEME_FIELDS[(f.group, f.name)])
            value = "" if value is None else str(value)
            if value not in values:
                values = [value] + values
            self._values = values
            w = Gtk.DropDown.new_from_strings([_(CHOICES[v]) if v in CHOICES else v for v in values])
            w.set_selected(values.index(value))
            w.connect("notify::selected", lambda d, _p: self._store(self._values[d.get_selected()]))
        elif f.kind == "number":
            lo, hi = f.range
            step = 0.05 if f.digits else 1
            w = Gtk.SpinButton.new_with_range(lo, hi, step)
            w.set_digits(f.digits)
            w.set_value(float(value or 0))
            w.connect("value-changed", lambda s: self._store(round(s.get_value(), 2) if f.digits else int(s.get_value())))
        elif f.kind == "color":
            w = Gtk.Box(spacing=6)
            self.color = Gtk.ColorDialogButton(dialog=Gtk.ColorDialog(with_alpha=False))
            rgba = Gdk.RGBA()
            if value and rgba.parse(value):
                self.color.set_rgba(rgba)
            self.color.connect("notify::rgba", lambda b, _p: self._store(rgba_hex(b.get_rgba())))
            auto = Gtk.Button(label=_("Auto"), css_classes=["flat"], tooltip_text=_("Pick the color automatically"))
            auto.connect("clicked", lambda _b: self._store(""))
            w.append(auto)
            w.append(self.color)
        elif f.kind == "font":
            w = Gtk.FontDialogButton(dialog=Gtk.FontDialog(), use_font=True)
            if value:
                w.set_font_desc(Pango.FontDescription.from_string(value))
            w.connect("notify::font-desc", lambda b, _p: self._store(b.get_font_desc().to_string()))
        elif f.kind == "media":
            w = Gtk.Box(spacing=6)
            pick = Gtk.Button(label=_("Choose…"))
            pick.connect("clicked", lambda _b: self._pick_media())
            w.append(pick)
        else:
            w = Gtk.Entry(text=str(value or ""), width_chars=24)
            w.connect("changed", lambda e: self._store(e.get_text()))
        return w

    def _toggled(self, check):
        on = check.get_active()
        self.control.set_sensitive(on)
        if on:
            self.window.doc.set(self.field, self.window.doc.get(self.field) if self.window.doc.has(self.field)
                                else self.field.default())
        else:
            self.window.doc.unset(self.field)
        self._sync_subtitle()
        self.window.changed()

    def _store(self, value):
        if not self.check.get_active():
            return
        self.window.doc.set(self.field, value)
        self._sync_subtitle()
        self.window.changed()

    def _sync_subtitle(self):
        doc, f = self.window.doc, self.field
        if not doc.has(f):
            self.set_subtitle(_("Not changed by the theme"))
        elif f.kind == "media":
            value = doc.get(f) or ""
            self.set_subtitle(value[9:] if value.startswith("embedded:") else (Path(value).name or _("None")))
        elif f.kind == "color" and not doc.get(f):
            self.set_subtitle(_("Automatic"))
        else:
            self.set_subtitle("")

    def _pick_media(self):
        dialog = Gtk.FileDialog(title=self.get_title())
        images = Gtk.FileFilter(name=_("Pictures and videos"))
        for ext in sorted(ht.MEDIA_EXT):
            images.add_suffix(ext[1:])
        dialog.set_default_filter(images)

        def done(d, result):
            try:
                file = d.open_finish(result)
            except GLib.Error:
                return
            self.window.doc.media(self.field, file.get_path())
            self._sync_subtitle()
            self.window.changed()
        dialog.open(self.window, None, done)


class Studio(Adw.ApplicationWindow):
    def __init__(self, app, doc):
        super().__init__(application=app, title=_("Theme Studio"), default_width=1040, default_height=760)
        self.doc = doc
        self.fields = model.fields()
        self.snapshot = None
        self._media = None

        self.toast = Adw.ToastOverlay()
        self.split = Adw.NavigationSplitView(min_sidebar_width=220, max_sidebar_width=280)
        self.toast.set_child(self.split)
        breakpoint = Adw.Breakpoint.new(Adw.BreakpointCondition.parse("max-width: 720sp"))
        breakpoint.add_setter(self.split, "collapsed", True)
        self.add_breakpoint(breakpoint)
        self.set_content(self.toast)

        self.pages = Gtk.Stack(transition_type=Gtk.StackTransitionType.CROSSFADE)
        self.sidebar = Gtk.ListBox(css_classes=["navigation-sidebar"])
        self.sidebar.connect("row-selected", self._select)
        sections = [("main", _("Theme"), "document-properties-symbolic")]
        sections += [(g, _(GROUPS[g][0]), GROUPS[g][1]) for g in self.fields if self.fields[g]]
        sections += [("sound-files", _("Own sounds"), "audio-x-generic-symbolic"),
                     ("icon-files", _("Own icons"), "image-x-generic-symbolic"),
                     ("shell-css", _("Shell styles"), "text-x-generic-symbolic"),
                     ("check", _("Check and publish"), "object-select-symbolic")]
        for name, title, icon in sections:
            row = Gtk.ListBoxRow()
            row.name = name
            box = Gtk.Box(spacing=12, margin_top=8, margin_bottom=8, margin_start=6)
            box.append(Gtk.Image(icon_name=icon))
            box.append(Gtk.Label(label=title, xalign=0))
            row.set_child(box)
            self.sidebar.append(row)

        side_header = Adw.HeaderBar()
        menu = Gio.Menu()
        menu.append(_("Start from the current look"), "app.from-current")
        menu.append(_("Open a theme file…"), "app.open")
        menu.append(_("Export to a file…"), "app.export")
        menu.append(_("Restore my look"), "app.restore")
        side_header.pack_end(Gtk.MenuButton(icon_name="open-menu-symbolic", menu_model=menu,
                                            tooltip_text=_("Main menu")))
        side_view = Adw.ToolbarView(content=Gtk.ScrolledWindow(child=self.sidebar))
        side_view.add_top_bar(side_header)
        self.split.set_sidebar(Adw.NavigationPage(title=_("Theme Studio"), child=side_view))

        self.header = Adw.HeaderBar()
        self.title = Adw.WindowTitle()
        self.header.set_title_widget(self.title)
        save = Gtk.Button(label=_("Save"), css_classes=["suggested-action"],
                          tooltip_text=_("Add to your themes in Settings"))
        save.connect("clicked", lambda _b: self.save())
        self.try_button = Gtk.Button(label=_("Try on the desktop"))
        self.try_button.connect("clicked", lambda _b: self.try_on())
        self.header.pack_end(save)
        self.header.pack_end(self.try_button)
        content = Adw.ToolbarView(content=self.pages)
        content.add_top_bar(self.header)
        self.content_page = Adw.NavigationPage(title=_("Theme"), child=content)
        self.split.set_content(self.content_page)

        self.build()
        self.sidebar.select_row(self.sidebar.get_row_at_index(0))

    # Страницы

    def build(self):
        for child in list(self.pages):
            self.pages.remove(child)
        self.pages.add_named(self._main_page(), "main")
        for group, fields in self.fields.items():
            if fields:
                self.pages.add_named(self._group_page(group, fields), group)
        self.pages.add_named(self._sounds_page(), "sound-files")
        self.pages.add_named(self._icons_page(), "icon-files")
        self.pages.add_named(self._css_page(), "shell-css")
        self.pages.add_named(self._check_page(), "check")
        self.changed(dirty=False)

    def _select(self, _box, row):
        if not row:
            return
        self.pages.set_visible_child_name(row.name)
        self.content_page.set_title(row.get_child().get_last_child().get_label())
        self.split.set_show_content(True)
        if row.name == "check":
            self._run_check()

    def _main_page(self):
        page = Adw.PreferencesPage()
        group = Adw.PreferencesGroup()
        self.preview = Preview(self)
        group.add(self.preview)
        page.add(group)
        about = Adw.PreferencesGroup(title=_("About the theme"),
                                     description=_("Tick a setting to put it into the theme. Unticked settings "
                                                   "stay as each person has them."))
        for key, title in (("name", _("Theme name")), ("author", _("Author")), ("description", _("Description"))):
            row = Adw.EntryRow(title=title, text=self.doc.meta(key))
            row.connect("changed", lambda r, k=key: (self.doc.meta(k, r.get_text()), self.changed()))
            about.add(row)
        page.add(about)
        return page

    def _group_page(self, group, fields):
        page = Adw.PreferencesPage()
        box = Adw.PreferencesGroup(title=_(GROUPS[group][0]))
        for f in fields:
            box.add(FieldRow(self, f))
        page.add(box)
        if group == "sounds":
            page.add(Adw.PreferencesGroup(description=_("Own sounds from the “Own sounds” page replace this.")))
        return page

    def _sounds_page(self):
        page = Adw.PreferencesPage()
        box = Adw.PreferencesGroup(title=_("Own sounds"),
                                   description=_("Ogg or WAV up to 4 MB. Events without a sound use the HypeDE sounds."))
        current = self.doc.sounds()
        for event, title in SOUNDS.items():
            row = Adw.ActionRow(title=_(title), subtitle=current.get(event, _("HypeDE sound")))
            play = Gtk.Button(icon_name="media-playback-start-symbolic", valign=Gtk.Align.CENTER,
                              css_classes=["flat"], tooltip_text=_("Play"), sensitive=event in current)
            play.connect("clicked", lambda _b, e=event: self._play(e))
            pick = Gtk.Button(label=_("Choose…"), valign=Gtk.Align.CENTER)
            pick.connect("clicked", lambda _b, e=event, r=row, p=play: self._pick_sound(e, r, p))
            drop = Gtk.Button(icon_name="edit-delete-symbolic", valign=Gtk.Align.CENTER, css_classes=["flat"],
                              tooltip_text=_("Remove"))
            drop.connect("clicked", lambda _b, e=event, r=row, p=play: (
                self.doc.remove_sound(e), r.set_subtitle(_("HypeDE sound")), p.set_sensitive(False), self.changed()))
            for w in (play, pick, drop):
                row.add_suffix(w)
            box.add(row)
        page.add(box)
        return page

    def _pick_sound(self, event, row, play):
        dialog = Gtk.FileDialog(title=_(SOUNDS[event]))
        sounds = Gtk.FileFilter(name=_("Sounds"))
        for ext in model.SOUND_EXT:
            sounds.add_suffix(ext[1:])
        dialog.set_default_filter(sounds)

        def done(d, result):
            try:
                path = d.open_finish(result).get_path()
            except GLib.Error:
                return
            if os.path.getsize(path) > ht.MAX_SOUND:
                self.say(_("The sound is larger than 4 MB"))
                return
            self.doc.set_sound(event, path)
            row.set_subtitle(self.doc.sounds()[event])
            play.set_sensitive(True)
            self.changed()
        dialog.open(self, None, done)

    def _play(self, event):
        raw = self.doc.sound_bytes(event)
        if not raw:
            return
        tmp = Path(tempfile.gettempdir()) / f"hypede-studio-{event}{Path(self.doc.sounds()[event]).suffix}"
        tmp.write_bytes(raw)
        self._media = Gtk.MediaFile.new_for_filename(str(tmp))
        self._media.play()

    def _icons_page(self):
        page = Adw.PreferencesPage()
        add = Adw.PreferencesGroup(title=_("Own icons"),
                                   description=_("SVG or PNG. Other icons come from the base icon theme."))
        self.icon_category = Adw.ComboRow(title=_("Kind"), model=Gtk.StringList.new(model.ICON_CATEGORIES))
        self.icon_name = Adw.EntryRow(title=_("Icon name, e.g. firefox or folder"))
        choose_app = Gtk.Button(icon_name="view-app-grid-symbolic", valign=Gtk.Align.CENTER, css_classes=["flat"],
                                tooltip_text=_("Pick an installed app"))
        choose_app.connect("clicked", lambda _b: self._pick_app())
        self.icon_name.add_suffix(choose_app)
        pick = Adw.ButtonRow(title=_("Choose a picture and add"), start_icon_name="list-add-symbolic")
        pick.connect("activated", lambda _r: self._pick_icon())
        for w in (self.icon_category, self.icon_name, pick):
            add.add(w)
        page.add(add)
        self.icon_list = Adw.PreferencesGroup(title=_("In the theme"))
        page.add(self.icon_list)
        self._fill_icons()
        return page

    def _fill_icons(self):
        for row in getattr(self, "_icon_rows", []):
            self.icon_list.remove(row)
        self._icon_rows = []
        for key in self.doc.icons():
            row = Adw.ActionRow(title=key)
            tex = texture(self.doc.icon_bytes(key), 32)
            if tex:
                row.add_prefix(Gtk.Image(paintable=tex, pixel_size=32))
            drop = Gtk.Button(icon_name="edit-delete-symbolic", valign=Gtk.Align.CENTER, css_classes=["flat"])
            drop.connect("clicked", lambda _b, k=key: (self.doc.remove_icon(k), self._fill_icons(), self.changed()))
            row.add_suffix(drop)
            self.icon_list.add(row)
            self._icon_rows.append(row)
        if not self._icon_rows:
            row = Adw.ActionRow(title=_("No icons yet"))
            self.icon_list.add(row)
            self._icon_rows.append(row)

    def _pick_app(self):
        apps = sorted((a for a in Gio.AppInfo.get_all() if a.should_show() and a.get_icon()),
                      key=lambda a: a.get_display_name().lower())
        dialog = Adw.Dialog(title=_("Pick an app"), content_width=420, content_height=560)
        search = Gtk.SearchEntry(margin_start=12, margin_end=12, margin_top=6, margin_bottom=6)
        listbox = Gtk.ListBox(css_classes=["boxed-list"], margin_start=12, margin_end=12, margin_bottom=12)
        for a in apps:
            icon = a.get_icon()
            name = icon.get_names()[0] if isinstance(icon, Gio.ThemedIcon) else Path(a.get_id() or "").stem
            row = Adw.ActionRow(title=a.get_display_name(), subtitle=name, activatable=True)
            row.add_prefix(Gtk.Image(gicon=icon, pixel_size=32))
            row.icon = name
            listbox.append(row)
        listbox.set_filter_func(lambda r: search.get_text().lower() in r.get_title().lower())
        search.connect("search-changed", lambda _s: listbox.invalidate_filter())
        listbox.connect("row-activated", lambda _l, r: (self.icon_category.set_selected(0),
                                                       self.icon_name.set_text(r.icon), dialog.close()))
        box = Gtk.Box(orientation=Gtk.Orientation.VERTICAL)
        box.append(search)
        box.append(Gtk.ScrolledWindow(child=listbox, vexpand=True))
        view = Adw.ToolbarView(content=box)
        view.add_top_bar(Adw.HeaderBar())
        dialog.set_child(view)
        dialog.present(self)

    def _pick_icon(self):
        name = self.icon_name.get_text().strip()
        if not name:
            self.say(_("Type the icon name first"))
            return
        dialog = Gtk.FileDialog(title=name)
        pictures = Gtk.FileFilter(name="SVG, PNG")
        pictures.add_suffix("svg")
        pictures.add_suffix("png")
        dialog.set_default_filter(pictures)

        def done(d, result):
            try:
                path = d.open_finish(result).get_path()
            except GLib.Error:
                return
            category = model.ICON_CATEGORIES[self.icon_category.get_selected()]
            try:
                self.doc.set_icon(category, name, path)
            except ht.ThemeError as e:
                self.say(str(e))
                return
            self.icon_name.set_text("")
            self._fill_icons()
            self.changed()
        dialog.open(self, None, done)

    def _css_page(self):
        box = Gtk.Box(orientation=Gtk.Orientation.VERTICAL)
        bar = Gtk.Box(spacing=6, margin_start=12, margin_end=12, margin_top=10, margin_bottom=6)
        bar.append(Gtk.Label(label=_("CSS for the shell, applied after the HypeDE styles."), xalign=0, hexpand=True,
                             wrap=True, css_classes=["dim-label"]))
        snippets = Gio.Menu()
        actions = Gio.SimpleActionGroup()
        for i, (title, _text) in enumerate(SNIPPETS):
            snippets.append(_(title), f"css.snippet{i}")
            action = Gio.SimpleAction(name=f"snippet{i}")
            action.connect("activate", lambda _a, _p, i=i: self._insert_snippet(i))
            actions.add_action(action)
        box.insert_action_group("css", actions)
        bar.append(Gtk.MenuButton(label=_("Insert an example"), menu_model=snippets))
        box.append(bar)
        self.css_buffer = Gtk.TextBuffer(text=self.doc.css())
        self.css_buffer.connect("changed", lambda b: (self.doc.set_css(b.get_property("text")), self.changed()))
        view = Gtk.TextView(buffer=self.css_buffer, monospace=True, css_classes=["studio-css"],
                            wrap_mode=Gtk.WrapMode.WORD_CHAR)
        box.append(Gtk.ScrolledWindow(child=view, vexpand=True))
        return box

    def _insert_snippet(self, i):
        self.css_buffer.insert_at_cursor(("\n" if self.css_buffer.get_char_count() else "") + SNIPPETS[i][1])

    def _check_page(self):
        page = Adw.PreferencesPage()
        status = Adw.PreferencesGroup(title=_("Check the theme"))
        self.size_row = Adw.ActionRow(title=_("File size"), css_classes=["studio-size"])
        self.problems_row = Adw.ActionRow(title=_("Problems"), subtitle=_("Not checked yet"))
        recheck = Gtk.Button(label=_("Check again"), valign=Gtk.Align.CENTER)
        recheck.connect("clicked", lambda _b: self._run_check())
        self.problems_row.add_suffix(recheck)
        status.add(self.size_row)
        status.add(self.problems_row)
        page.add(status)
        share = Adw.PreferencesGroup(title=_("Share"))
        export = Adw.ButtonRow(title=_("Export to a file…"), start_icon_name="document-save-symbolic")
        export.connect("activated", lambda _r: self.export())
        self.publish_row = Adw.ButtonRow(title=_("Publish on extensions.hypede.xyz"),
                                         start_icon_name="send-to-symbolic")
        self.publish_row.connect("activated", lambda _r: self.publish())
        share.add(export)
        share.add(self.publish_row)
        page.add(share)
        return page

    def _run_check(self):
        self.problems_row.set_subtitle(_("Checking…"))
        doc = model.Document(self.doc.theme)

        def work():
            problems = doc.problems()
            GLib.idle_add(self._show_check, problems)
        threading.Thread(target=work, daemon=True).start()

    def _show_check(self, problems):
        text = [_("The theme has no name") if p == "no-name" else p for p in problems]
        self.problems_row.set_subtitle("\n".join(text) if text else _("All good"))
        return GLib.SOURCE_REMOVE

    # Действия

    def changed(self, dirty=True):
        name = self.doc.meta("name") or _("New theme")
        self.title.set_title(name + (" •" if self.doc.dirty and dirty else ""))
        size = self.doc.size()
        self.title.set_subtitle(human(size))
        if hasattr(self, "size_row"):
            self.size_row.set_subtitle(human(size) + (_(" — larger than the 4 MB catalog limit")
                                                      if size > model.CATALOG_LIMIT else ""))
        if hasattr(self, "preview"):
            self.preview.refresh()

    def say(self, text):
        self.toast.add_toast(Adw.Toast(title=text, timeout=4))

    def _ready(self):
        if not self.doc.meta("name").strip():
            self.say(_("Give the theme a name first"))
            self.sidebar.select_row(self.sidebar.get_row_at_index(0))
            return False
        return True

    def publish(self):
        if not self._ready():
            return
        if self.doc.size() > model.CATALOG_LIMIT:
            return self.say(_("The theme is larger than the 4 MB catalog limit"))
        if not publish.account.signed_in():
            dialog = Adw.AlertDialog(heading=_("Sign in to HypeDE"), body=_(
                "Themes are published from your HypeDE account. Sign in or create one, then press Publish again."))
            dialog.add_response("cancel", _("Cancel"))
            dialog.add_response("signin", _("Sign in"))
            dialog.set_response_appearance("signin", Adw.ResponseAppearance.SUGGESTED)
            dialog.connect("response", lambda _d, r: r == "signin" and Gio.Subprocess.new(
                ["hypede-account"], Gio.SubprocessFlags.NONE))
            return dialog.present(self)
        name = self.doc.meta("name")
        again = publish.is_published(name)
        dialog = Adw.AlertDialog(
            heading=(_("Send a new version of “{name}”?") if again else _("Publish “{name}”?")).format(name=name),
            body=_("A moderator checks the theme before it appears in the catalog. By publishing you confirm that "
                   "you have the right to share everything in it: wallpapers, sounds, icons and fonts."))
        dialog.add_response("cancel", _("Cancel"))
        dialog.add_response("publish", _("Publish"))
        dialog.set_response_appearance("publish", Adw.ResponseAppearance.SUGGESTED)
        dialog.connect("response", lambda _d, r: r == "publish" and self._send())
        dialog.present(self)

    def _send(self):
        self.publish_row.set_sensitive(False)
        doc = model.Document(self.doc.theme)

        def work():
            try:
                publish.send(doc)
                text = _("Sent for review. The theme appears in the catalog once a moderator approves it.")
            except publish.account.ApiError as e:
                text = e.explain()
            GLib.idle_add(lambda: self.publish_row.set_sensitive(True) or self.say(text))
        threading.Thread(target=work, daemon=True).start()

    def save(self):
        if not self._ready():
            return None
        try:
            ref = self.doc.install()
        except ht.ThemeError as e:
            self.say(str(e))
            return None
        self.changed(dirty=False)
        self.say(_("Saved to your themes"))
        return ref

    def try_on(self):
        if not self.snapshot:
            self.snapshot = Path(GLib.get_user_cache_dir()) / "hypede" / "studio-before.json"
            self.snapshot.parent.mkdir(parents=True, exist_ok=True)
            subprocess.run(["hypede-theme", "export", str(self.snapshot), "--no-embed"], check=False)
        ref = self.save()
        if ref:
            self._spawn(["hypede-theme", "apply", ref], _("The theme is on the desktop. “Restore my look” brings "
                                                          "yours back."))

    def restore(self):
        if not self.snapshot or not self.snapshot.is_file():
            self.say(_("Nothing to restore: the theme was not tried yet"))
            return
        self._spawn(["hypede-theme", "apply", str(self.snapshot), "--direct"], _("Your look is back"))

    def _spawn(self, argv, done_text):
        if not shutil.which(argv[0]):
            self.say(_("hypede-theme is not installed"))
            return
        self.try_button.set_sensitive(False)

        def finished(proc, result):
            try:
                proc.wait_check_finish(result)
                self.say(done_text)
            except GLib.Error:
                self.say(_("Could not apply the theme"))
            self.try_button.set_sensitive(True)
        proc = Gio.Subprocess.new(argv, Gio.SubprocessFlags.STDERR_SILENCE)
        proc.wait_check_async(None, finished)

    def export(self):
        if not self._ready():
            return
        dialog = Gtk.FileDialog(title=_("Export theme"), initial_name=ht.slug(self.doc.meta("name")) + ".json")

        def done(d, result):
            try:
                path = d.save_finish(result).get_path()
            except GLib.Error:
                return
            self.doc.save(path)
            self.changed(dirty=False)
            self.say(_("Exported"))
        dialog.save(self, None, done)

    def open_file(self):
        dialog = Gtk.FileDialog(title=_("Open a theme"))
        themes = Gtk.FileFilter(name=_("HypeDE themes"))
        themes.add_suffix("json")
        dialog.set_default_filter(themes)

        def done(d, result):
            try:
                path = d.open_finish(result).get_path()
            except GLib.Error:
                return
            try:
                self.load(model.Document.from_ref(path))
            except ht.ThemeError as e:
                self.say(str(e))
        dialog.open(self, None, done)

    def show_page(self, name):
        for row in self.sidebar:
            if row.name == name:
                self.sidebar.select_row(row)

    def load(self, doc):
        self.doc = doc
        self.build()
        self.sidebar.select_row(self.sidebar.get_row_at_index(0))


class App(Adw.Application):
    def __init__(self):
        super().__init__(application_id=APP_ID, flags=Gio.ApplicationFlags.HANDLES_COMMAND_LINE)
        self.window = None

    def do_startup(self):
        Adw.Application.do_startup(self)
        look.load(CSS)
        for name, callback in (("from-current", lambda: self.window.load(model.Document.from_current())),
                               ("open", lambda: self.window.open_file()),
                               ("export", lambda: self.window.export()),
                               ("restore", lambda: self.window.restore())):
            action = Gio.SimpleAction(name=name)
            action.connect("activate", lambda _a, _p, c=callback: c())
            self.add_action(action)

    def do_command_line(self, command_line):
        args = command_line.get_arguments()[1:]
        page = None
        if "--page" in args:
            i = args.index("--page")
            page = args[i + 1] if i + 1 < len(args) else None
            del args[i:i + 2]
        try:
            doc = model.Document.from_ref(args[0]) if args else model.Document.from_current()
        except ht.ThemeError as e:
            print(f"hypede-theme-studio: {e}", file=sys.stderr)
            doc = model.Document.from_current()
        if not args:
            doc.meta("name", "")
        if self.window:
            self.window.load(doc)
        else:
            self.window = Studio(self, doc)
        if page:
            self.window.show_page(page)
        self.window.present()
        return 0


def main() -> int:
    localedir = os.environ.get("HYPEDE_LOCALEDIR", "/usr/share/locale")
    try:
        import locale
        locale.setlocale(locale.LC_ALL, "")
    except Exception:  # noqa: BLE001 — без локали работаем по-английски
        pass
    gettext.bindtextdomain("hypede", localedir)
    gettext.textdomain("hypede")
    if "HypeDE" in os.environ.get("XDG_CURRENT_DESKTOP", "").split(":") and "DCONF_PROFILE" not in os.environ:
        os.environ["DCONF_PROFILE"] = "hypede"
    return App().run(sys.argv)
