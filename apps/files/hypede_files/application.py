"""Приложение: разбор командной строки, окна, общий буфер обмена."""

from __future__ import annotations

import gettext
import locale
import os
import sys

import gi

if "HypeDE" in os.environ.get("XDG_CURRENT_DESKTOP", "").split(":"):
    os.environ["DCONF_PROFILE"] = "hypede"

gi.require_version("Gtk", "4.0")
gi.require_version("Adw", "1")
gi.require_version("Gdk", "4.0")

from gi.repository import Adw, Gdk, Gio, GLib, Gtk  # noqa: E402

from . import __version__  # noqa: E402
from .operations import OperationsManager  # noqa: E402
from .prefs import Preferences  # noqa: E402

APP_ID = "dev.hypede.Files"

FILE_MANAGER1 = "org.freedesktop.FileManager1"
_FILE_MANAGER1_XML = """<node><interface name="org.freedesktop.FileManager1">
  <method name="ShowFolders"><arg type="as" direction="in"/><arg type="s" direction="in"/></method>
  <method name="ShowItems"><arg type="as" direction="in"/><arg type="s" direction="in"/></method>
  <method name="ShowItemProperties"><arg type="as" direction="in"/><arg type="s" direction="in"/></method>
</interface></node>"""
_DATA_DIR = os.path.dirname(os.path.abspath(__file__))


def _setup_i18n() -> None:
    localedir = os.environ.get("HYPEDE_LOCALEDIR")
    if not localedir:
        marker = os.sep + os.path.join("share", "hypede", "files")
        prefix = _DATA_DIR.split(marker)[0] if marker in _DATA_DIR else "/usr"
        localedir = os.path.join(prefix, "share", "locale")
    try:
        locale.setlocale(locale.LC_ALL, "")
    except locale.Error:
        pass
    gettext.bindtextdomain("hypede", localedir)
    gettext.textdomain("hypede")


class Application(Adw.Application):
    def __init__(self):
        super().__init__(application_id=APP_ID,
                         flags=Gio.ApplicationFlags.HANDLES_OPEN | Gio.ApplicationFlags.HANDLES_COMMAND_LINE)
        self.version = __version__
        self.prefs: Preferences | None = None
        self.operations: OperationsManager | None = None
        self.clipboard_files: list[Gio.File] = []
        self.clipboard_cut = False
        self.add_main_option("search", ord("s"), GLib.OptionFlags.NONE, GLib.OptionArg.STRING,
                             "Search in the given (or home) folder", "QUERY")
        self.add_main_option("new-window", ord("w"), GLib.OptionFlags.NONE, GLib.OptionArg.NONE,
                             "Always open a new window", None)
        self.add_main_option("version", 0, GLib.OptionFlags.NONE, GLib.OptionArg.NONE,
                             "Show the version", None)
        self.set_inactivity_timeout(10000)
        self._fm1_ids: tuple[int, int] | None = None

    def do_dbus_register(self, connection, object_path):
        info = Gio.DBusNodeInfo.new_for_xml(_FILE_MANAGER1_XML).interfaces[0]
        try:
            registration = connection.register_object("/org/freedesktop/FileManager1", info,
                                                      self._on_file_manager1_call, None, None)
        except GLib.Error:
            registration = 0
        owner = Gio.bus_own_name_on_connection(connection, FILE_MANAGER1, Gio.BusNameOwnerFlags.NONE, None, None)
        self._fm1_ids = (registration, owner)
        return Adw.Application.do_dbus_register(self, connection, object_path)

    def do_dbus_unregister(self, connection, object_path):
        if self._fm1_ids:
            registration, owner = self._fm1_ids
            if registration:
                connection.unregister_object(registration)
            Gio.bus_unown_name(owner)
            self._fm1_ids = None
        Adw.Application.do_dbus_unregister(self, connection, object_path)

    def _on_file_manager1_call(self, _connection, _sender, _path, _iface, method, parameters, invocation):
        uris, startup_id = parameters.unpack()
        files = [Gio.File.new_for_uri(uri) if "://" in uri else Gio.File.new_for_path(uri) for uri in uris]
        if method == "ShowFolders":
            self.show(files, [], startup_id)
        else:
            folders, selected = [], []
            for file in files:
                parent = file.get_parent()
                if parent is None:
                    folders.append(file)
                    selected.append([])
                    continue
                for i, folder in enumerate(folders):
                    if folder.equal(parent):
                        selected[i].append(file.get_uri())
                        break
                else:
                    folders.append(parent)
                    selected.append([file.get_uri()])
            self.show(folders, selected, startup_id, details=method == "ShowItemProperties")
        invocation.return_value(None)

    def show(self, folders: list[Gio.File], selected: list[list[str]], startup_id: str = "",
             details: bool = False) -> None:
        """Открыть папки и выделить в них файлы."""
        from .window import Window

        window = self.get_active_window()
        for i, folder in enumerate(folders):
            if window is None:
                window = Window(self, folder)
                view = window.view
            else:
                view = window.show_folder(folder)
            uris = selected[i] if i < len(selected) else []
            if uris and view is not None:
                view.reveal(uris)
        if window is None:
            return
        if details:
            self.prefs["show-details"] = True
        if startup_id:
            window.set_startup_id(startup_id)
        window.present()

    def do_startup(self):
        Adw.Application.do_startup(self)
        self.prefs = Preferences()
        self.operations = OperationsManager()
        self.set_accels_for_action("app.quit", ["<Control>q"])
        quit_action = Gio.SimpleAction.new("quit", None)
        quit_action.connect("activate", lambda *_: self.quit())
        self.add_action(quit_action)

        provider = Gtk.CssProvider()
        provider.load_from_path(os.path.join(_DATA_DIR, "style.css"))
        Gtk.StyleContext.add_provider_for_display(Gdk.Display.get_default(), provider,
                                                  Gtk.STYLE_PROVIDER_PRIORITY_APPLICATION)

    def do_handle_local_options(self, options):
        if options.contains("version"):
            print(f"hypede-files {__version__}")
            return 0
        return -1

    def do_command_line(self, command_line):
        options = command_line.get_options_dict().end().unpack()
        args = command_line.get_arguments()[1:]
        files = [command_line.create_file_for_arg(arg) for arg in args]
        search = options.get("search")
        new_window = options.get("new-window", False)
        self._open(files, search=search, new_window=new_window)
        return 0

    def do_open(self, files, _n_files, _hint):
        self._open(list(files))

    def do_activate(self):
        self._open([])

    def _open(self, files: list[Gio.File], search: str | None = None, new_window: bool = False) -> None:
        from .window import Window

        home = Gio.File.new_for_path(GLib.get_home_dir())
        locations = []
        for file in files:
            kind = file.query_file_type(Gio.FileQueryInfoFlags.NONE, None)
            if kind not in (Gio.FileType.DIRECTORY, Gio.FileType.MOUNTABLE, Gio.FileType.UNKNOWN):
                parent = file.get_parent()
                locations.append(parent or home)
            else:
                locations.append(file)

        window = self.get_active_window()
        if window is None or new_window or search:
            window = Window(self, locations[0] if locations else home, search=search)
            locations = locations[1:]
        for location in locations:
            window.open_tab(location)
        window.present()

    def new_window(self, location: Gio.File | None = None) -> None:
        from .window import Window

        Window(self, location or Gio.File.new_for_path(GLib.get_home_dir())).present()


def main() -> int:
    if len(sys.argv) > 1 and sys.argv[1] == "--integrate-appimage":
        from . import appimages
        return appimages.main(sys.argv[2:])
    _setup_i18n()
    return Application().run(sys.argv)
