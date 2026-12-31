"""«Диспетчер задач» HypeDE."""

from __future__ import annotations

import functools
import gettext
import locale
import os
import signal
import sys
import time

import gi

if "HypeDE" in os.environ.get("XDG_CURRENT_DESKTOP", "").split(":"):
    os.environ["DCONF_PROFILE"] = "hypede"

gi.require_version("Gtk", "4.0")
gi.require_version("Adw", "1")
gi.require_version("Gdk", "4.0")

from gi.repository import Adw, Gio, GLib, GObject, Gtk, Pango  # noqa: E402

from . import look, procs  # noqa: E402

APP_ID = "dev.hypede.TaskManager"
REFRESH_MS = 2000
_ = gettext.gettext

def format_bytes(size: int) -> str:
    if size >= 1024 ** 3:
        return locale.format_string("%.1f", size / 1024 ** 3) + " " + _("GB")
    return locale.format_string("%.0f", size / 1024 ** 2) + " " + _("MB")


def known_program(program: str) -> tuple[str | None, str | None]:
    """Свои программы HypeDE без отдельного юнита."""
    return {
        "gnome-shell": (_("HypeDE shell"), "dev.hypede.Settings"),
        "hypede-desktop": (_("HypeDE desktop"), "dev.hypede.Files"),
    }.get(program, (None, None))


@functools.cache
def commands() -> dict[str, Gio.AppInfo]:
    """Программы по имени команды."""
    return {os.path.basename((info.get_commandline() or "").split(" %")[0]): info for info in Gio.AppInfo.get_all()}


class TaskRow(GObject.Object):
    __gtype_name__ = "HypedeTaskRow"

    name = GObject.Property(type=str, default="")
    cpu_text = GObject.Property(type=str, default="")
    memory_text = GObject.Property(type=str, default="")

    def __init__(self, task: procs.Task):
        super().__init__()
        self.key = task.key
        self.task = task
        self.cpu = 0.0
        self.memory = 0
        self.icon: Gio.Icon | None = None
        self._describe(task)
        self.update(task)

    def _describe(self, task: procs.Task) -> None:
        name, icon_id = known_program(task.program)
        info = None
        for app_id in (task.app_id, icon_id):
            if app_id:
                try:
                    info = Gio.DesktopAppInfo.new(f"{app_id}.desktop")
                except (TypeError, GLib.Error):
                    info = None
                if info:
                    break
        info = info or commands().get(task.program)
        self.name = name or (info.get_name() if info else task.program)
        self.icon = info.get_icon() if info else None

    def update(self, task: procs.Task) -> None:
        self.task = task
        self.cpu = task.cpu
        self.memory = task.memory
        self.cpu_text = locale.format_string("%.1f", task.cpu) + " %"
        self.memory_text = format_bytes(task.memory)


class TaskWindow(Adw.ApplicationWindow):
    def __init__(self, app: Adw.Application):
        super().__init__(application=app, title=_("Task Manager"), default_width=720, default_height=600)
        self._rows: dict[str, TaskRow] = {}
        self._previous: dict[int, int] = {}
        self._previous_time = 0.0
        self._previous_cpu = procs.cpu_times()
        self._cpus = procs.cpu_count()
        self._want_select: str | None = None

        toolbar = Adw.ToolbarView()
        header = Adw.HeaderBar()
        toolbar.add_top_bar(header)

        self.cpu, self.memory = self._meter(_("Processor")), self._meter(_("Memory"))
        meters = Gtk.Box(spacing=8, homogeneous=True, margin_top=6, margin_start=8, margin_end=8)
        meters.append(self.cpu)
        meters.append(self.memory)

        self.store = Gio.ListStore(item_type=TaskRow)
        self.selection = Gtk.SingleSelection(model=self.store, autoselect=False, can_unselect=True)
        self.selection.connect("notify::selected-item", lambda *_: self._sync_button())

        view = Gtk.ColumnView(model=self.selection, show_row_separators=False, css_classes=["data-table"],
                              reorderable=False)
        view.connect("activate", lambda *_: self._end())
        self._add_column(view, _("Task"), self._name_setup, self._name_bind, expand=True)
        self._add_column(view, _("CPU"), self._text_setup, lambda f, i: self._bind_text(i, "cpu-text"), fixed=110)
        self._add_column(view, _("Memory"), self._text_setup, lambda f, i: self._bind_text(i, "memory-text"),
                         fixed=130)
        title = view.get_first_child().get_first_child()
        while title := title.get_next_sibling():
            title.get_first_child().set_halign(Gtk.Align.END)
        scroller = Gtk.ScrolledWindow(child=view, vexpand=True, css_classes=["hypede-content-card"],
                                      overflow=Gtk.Overflow.HIDDEN)
        self._view = view
        self._vadjustment = scroller.get_vadjustment()

        self.end_button = Gtk.Button(label=_("End process"), css_classes=["destructive-action", "pill"],
                                     halign=Gtk.Align.END, sensitive=False)
        self.end_button.connect("clicked", lambda *_: self._end())
        bottom = Gtk.Box(margin_start=24, margin_end=8, margin_bottom=8, spacing=12)
        hint = Gtk.Label(label=_("CPU is the share of the whole processor: all cores are 100 %."),
                         xalign=0, hexpand=True, wrap=True, css_classes=["dim-label", "caption"])
        bottom.append(hint)
        bottom.append(self.end_button)

        box = Gtk.Box(orientation=Gtk.Orientation.VERTICAL)
        box.append(meters)
        box.append(scroller)
        box.append(bottom)
        toolbar.set_content(box)
        self.set_content(toolbar)

        close = Gio.SimpleAction.new("close", None)
        close.connect("activate", lambda *_: self.close())
        self.add_action(close)
        app.set_accels_for_action("win.close", ["Escape", "<Control>w"])

        self.refresh()
        self._timer = GLib.timeout_add(REFRESH_MS, self._tick)
        self.connect("close-request", self._on_close)

    def _meter(self, title: str) -> Gtk.Box:
        """Плитка с показателем и полоской."""
        tile = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=6, css_classes=["card", "hypede-tasks-meter"])
        tile.value, tile.bar = Gtk.Label(xalign=0, css_classes=["title-4", "numeric"]), Gtk.ProgressBar()
        tile.append(Gtk.Label(label=title, xalign=0, css_classes=["caption", "dim-label"]))
        tile.append(tile.value)
        tile.append(tile.bar)
        return tile

    # Колонки

    def _add_column(self, view, title, setup, bind, expand=False, fixed=None):
        factory = Gtk.SignalListItemFactory()
        factory.connect("setup", setup)
        factory.connect("bind", bind)
        factory.connect("unbind", self._unbind)
        column = Gtk.ColumnViewColumn(title=title, factory=factory, expand=expand)
        if fixed:
            column.set_fixed_width(fixed)
        view.append_column(column)

    def _name_setup(self, _factory, item):
        box = Gtk.Box(spacing=12)
        box.image = Gtk.Image(pixel_size=24)
        box.label = Gtk.Label(xalign=0, ellipsize=Pango.EllipsizeMode.END, hexpand=True)
        box.append(box.image)
        box.append(box.label)
        item.set_child(box)

    def _name_bind(self, _factory, item):
        box, row = item.get_child(), item.get_item()
        if row.icon:
            box.image.set_from_gicon(row.icon)
        else:
            box.image.set_from_icon_name("application-x-executable-symbolic")
        box.image.set_opacity(1 if row.icon else 0.4)
        item.binding = row.bind_property("name", box.label, "label", GObject.BindingFlags.SYNC_CREATE)

    def _text_setup(self, _factory, item):
        item.set_child(Gtk.Label(xalign=1, css_classes=["numeric"]))

    def _bind_text(self, item, prop):
        item.binding = item.get_item().bind_property(prop, item.get_child(), "label", GObject.BindingFlags.SYNC_CREATE)

    def _unbind(self, _factory, item):
        binding = getattr(item, "binding", None)
        if binding:
            binding.unbind()
            item.binding = None

    # Данные

    def _tick(self) -> bool:
        self.refresh()
        return GLib.SOURCE_CONTINUE

    def refresh(self) -> None:
        now = time.monotonic()
        current = procs.read_procs()
        seconds = now - self._previous_time if self._previous_time else REFRESH_MS / 1000
        tasks = procs.group(current, self._previous, seconds, self._cpus)
        self._previous = {p.pid: p.ticks for p in current}
        self._previous_time = now

        rows = []
        for task in tasks:
            row = self._rows.get(task.key)
            if row is None:
                row = self._rows[task.key] = TaskRow(task)
            else:
                row.update(task)
            rows.append(row)
        alive = {task.key for task in tasks}
        for key in [k for k in self._rows if k not in alive]:
            del self._rows[key]
        current = [self.store.get_item(i) for i in range(self.store.get_n_items())]
        if current != rows:
            selected = self.selection.get_selected_item()
            at_top = self._vadjustment.get_value() < 1
            self.store.splice(0, len(current), rows)
            if selected in rows:
                self.selection.set_selected(rows.index(selected))
            else:
                self.selection.set_selected(Gtk.INVALID_LIST_POSITION)
            if at_top and rows:
                self._view.scroll_to(0, None, Gtk.ListScrollFlags.NONE, None)

        busy, total = procs.cpu_times()
        pb, pt = self._previous_cpu
        self._previous_cpu = (busy, total)
        load = 100 * (busy - pb) / (total - pt) if total > pt else 0
        used, mem_total = procs.memory_info()
        self.cpu.value.set_label(f"{load:.0f} %")
        self.cpu.bar.set_fraction(load / 100)
        self.memory.value.set_label(_("%(used)s of %(total)s") % {
            "used": format_bytes(used), "total": format_bytes(mem_total)})
        self.memory.bar.set_fraction(used / mem_total if mem_total else 0)

        if self._want_select:
            self._select_app(self._want_select)
        self._sync_button()

    def select_app(self, app_id: str) -> None:
        self._want_select = app_id
        self._select_app(app_id)

    def _select_app(self, app_id: str) -> None:
        model = self.selection.get_model()
        for i in range(model.get_n_items()):
            if model.get_item(i).task.app_id == app_id:
                self.selection.set_selected(i)
                self._want_select = None
                return

    def _sync_button(self) -> None:
        row = self.selection.get_selected_item()
        self.end_button.set_sensitive(row is not None and row.task.program != "gnome-shell")

    def _end(self) -> None:
        row = self.selection.get_selected_item()
        if row is None or row.task.program == "gnome-shell":
            return
        task = row.task
        if task.can_stop_unit:
            try:
                Gio.Subprocess.new(["systemctl", "--user", "stop", task.unit], Gio.SubprocessFlags.NONE)
                return
            except GLib.Error:
                pass
        for pid in task.pids:
            try:
                os.kill(pid, signal.SIGTERM)
            except OSError:
                pass

    def _on_close(self, *_args) -> bool:
        if self._timer:
            GLib.source_remove(self._timer)
            self._timer = 0
        return False


class Application(Adw.Application):
    def __init__(self):
        super().__init__(application_id=APP_ID, flags=Gio.ApplicationFlags.HANDLES_COMMAND_LINE)
        self.add_main_option("select", 0, GLib.OptionFlags.NONE, GLib.OptionArg.STRING,
                             "Program to select (desktop file name without .desktop)", "ID")

    def do_startup(self):
        Adw.Application.do_startup(self)
        look.load(".hypede-tasks-meter { padding: 12px 16px 14px; }")

    def do_command_line(self, command_line):
        options = command_line.get_options_dict().end().unpack()
        window = self.get_active_window() or TaskWindow(self)
        if options.get("select"):
            window.select_app(options["select"])
        window.present()
        return 0


def main() -> int:
    localedir = os.environ.get("HYPEDE_LOCALEDIR", "/usr/share/locale")
    try:
        locale.setlocale(locale.LC_ALL, "")
    except locale.Error:
        pass
    gettext.bindtextdomain("hypede", localedir)
    gettext.textdomain("hypede")
    return Application().run(sys.argv)


if __name__ == "__main__":
    sys.exit(main())
