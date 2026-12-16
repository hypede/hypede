"""Запуск программ из «Файлов» и с рабочего стола."""

from __future__ import annotations

import os
import shutil
import threading
from collections.abc import Callable

from gi.repository import Gio, GLib, Gtk

from . import appimages
from .util import (_, appimage_env, is_appimage, is_program, is_windows_program, wine_command,
                   with_exec_bits)

LIBFUSE2 = appimages.LIBFUSE2


def run_program(file: Gio.File, parent: Gtk.Widget, report: Callable[[str], None]) -> bool:
    """True."""
    path = file.get_path()
    if not path:
        return False
    try:
        info = file.query_info("standard::content-type,unix::mode,access::can-execute",
                               Gio.FileQueryInfoFlags.NONE, None)
    except GLib.Error:
        return False
    name = file.get_basename() or ""
    content_type = info.get_content_type() or ""
    executable = info.get_attribute_boolean("access::can-execute")
    if is_windows_program(name, content_type):
        run_windows(path, name, parent, report)
        return True
    if not is_program(name, content_type, executable):
        return False

    def run() -> None:
        if is_appimage(name, content_type):
            run_appimage(file, parent, report)
            return
        spawn(file, os.environ.copy(), report)

    if executable:
        run()
        return True

    def done(dialog: Gtk.AlertDialog, result: Gio.AsyncResult) -> None:
        try:
            if dialog.choose_finish(result) != 1:
                return
        except GLib.Error:
            return
        try:
            os.chmod(path, with_exec_bits(info.get_attribute_uint32("unix::mode") & 0o7777))
        except OSError as error:
            report(_("Could not run “%s”: %s") % (name, error.strerror))
            return
        run()

    dialog = Gtk.AlertDialog(
        message=_("Run “%s”?") % name,
        detail=_("This is a program. Run it only if you trust where it came from."),
        buttons=[_("Cancel"), _("Allow and Run")], cancel_button=0, default_button=0)
    dialog.choose(parent.get_root(), None, done)
    return True


# Переменные, которые «Файлы» получили при своём запуске
_OWN_LAUNCH_ENV = ("GIO_LAUNCHED_DESKTOP_FILE", "GIO_LAUNCHED_DESKTOP_FILE_PID",
                   "DESKTOP_STARTUP_ID", "XDG_ACTIVATION_TOKEN")


def spawn(file: Gio.File, env: dict[str, str], report: Callable[[str], None]) -> None:
    path = file.get_path()
    for key in _OWN_LAUNCH_ENV:
        env.pop(key, None)
    launcher = Gio.SubprocessLauncher.new(Gio.SubprocessFlags.NONE)
    launcher.set_cwd(os.path.dirname(path))
    launcher.set_environ([f"{key}={value}" for key, value in env.items()])
    try:
        launcher.spawnv([path])
        Gtk.RecentManager.get_default().add_item(file.get_uri())
    except GLib.Error as error:
        report(_("Could not run “%s”: %s") % (file.get_basename(), error.message))


def run_appimage(file: Gio.File, parent: Gtk.Widget, report: Callable[[str], None]) -> None:
    """AppImage запускается по своей записи программы."""
    path = file.get_path()
    fuse2 = os.path.exists(LIBFUSE2)
    context = parent.get_display().get_app_launch_context()

    def launch(desktop: str | None) -> bool:
        info = Gio.DesktopAppInfo.new_from_filename(desktop) if desktop else None
        try:
            if info is None:
                raise GLib.Error("no desktop entry")
            info.launch_uris([], context)
            Gtk.RecentManager.get_default().add_item(file.get_uri())
        except GLib.Error:
            spawn(file, appimage_env(os.environ.copy(), fuse2), report)
        return GLib.SOURCE_REMOVE

    def work() -> None:
        try:
            desktop = appimages.integrate(path, not fuse2, GLib.get_user_data_dir())
        except Exception:  # noqa: BLE001 — запуск важнее записи в меню
            desktop = None
        GLib.idle_add(launch, desktop)

    threading.Thread(target=work, daemon=True).start()


def run_windows(path: str, name: str, parent: Gtk.Widget, report: Callable[[str], None]) -> None:
    """Программа Windows: через Wine, а если его нет — предложить поставить."""
    wine = shutil.which("wine")
    if wine:
        launcher = Gio.SubprocessLauncher.new(Gio.SubprocessFlags.STDOUT_SILENCE | Gio.SubprocessFlags.STDERR_SILENCE)
        launcher.set_cwd(os.path.dirname(path))
        try:
            launcher.spawnv(wine_command(wine, path))
            report(_("Starting “%s” with Wine. The first start takes up to a minute.") % name)
        except GLib.Error as error:
            report(_("Could not run “%s”: %s") % (name, error.message))
        return

    def done(dialog: Gtk.AlertDialog, result: Gio.AsyncResult) -> None:
        try:
            if dialog.choose_finish(result) != 1:
                return
        except GLib.Error:
            return
        script = 'sudo pacman -S --needed wine && echo && echo "$0"; read -r _'
        try:
            Gio.Subprocess.new(["hypede-terminal", "-e", "sh", "-c", script,
                                _("Done. Open the program again. Press Enter to close.")],
                               Gio.SubprocessFlags.NONE)
        except GLib.Error as error:
            report(error.message)

    dialog = Gtk.AlertDialog(
        message=_("“%s” is a Windows program") % name,
        detail=_("Wine runs many Windows programs on Linux. Install it now? It takes about 1 GB."),
        buttons=[_("Cancel"), _("Install Wine")], cancel_button=0, default_button=1)
    dialog.choose(parent.get_root(), None, done)
