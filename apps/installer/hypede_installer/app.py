"""Установщик HypeOS."""

from __future__ import annotations

import gettext
import os
import random
import sys

import gi

gi.require_version("Gtk", "4.0")
gi.require_version("Adw", "1")
gi.require_version("Gdk", "4.0")

from gi.repository import Adw, Gdk, Gio, GLib, Gtk  # noqa: E402

from . import __version__, logic  # noqa: E402
from .shapes import ShapeLoader  # noqa: E402

APP_ID = "dev.hypede.Installer"
INSTALL = os.environ.get("HYPEDE_INSTALL_BIN", "/usr/local/bin/hypede-install")
AVATAR_DIRS = [d for d in (os.environ.get("HYPEDE_AVATAR_DIR"), "/usr/share/hypede/avatars") if d]
LOG = os.path.join(GLib.get_tmp_dir(), "hypede-install.log")
_ = gettext.gettext


def N_(text: str) -> str:  # noqa: N802 — помечает строку для перевода, переводит _()
    return text


CSS = """
.installer-hero { font-size: 26pt; font-weight: 800; }
.installer-warning { padding: 12px 16px; border-radius: 16px;
  background: alpha(@warning_bg_color, 0.18); }
.installer-done-icon { color: @accent_fg_color; background: @accent_bg_color;
  border-radius: 999px; padding: 18px; }
.installer-error-icon { color: @error_fg_color; background: @error_bg_color;
  border-radius: 999px; padding: 18px; }
.avatar-choice { padding: 3px; border-radius: 999px; }
.avatar-choice:checked { box-shadow: inset 0 0 0 3px @accent_bg_color; background: none; }
"""


def human_size(size: int) -> str:
    gb = size / 1000 ** 3
    return _("%d GB") % round(gb) if gb < 1000 else _("%.1f TB") % (gb / 1000)


def disk_title(disk: logic.Disk) -> str:
    return f"{disk.model or _('Disk')} · {human_size(disk.size)}"


def disk_subtitle(disk: logic.Disk) -> str:
    parts = [disk.path]
    if disk.removable or disk.transport == "usb":
        parts.append(_("USB drive"))
    if disk.systems:
        parts.append(_("has %s") % ", ".join(disk.systems))
    else:
        parts.append(_("no other system found"))
    return " · ".join(parts)


def avatars() -> list[str]:
    for d in AVATAR_DIRS:
        if os.path.isdir(d):
            return sorted(os.path.join(d, f) for f in os.listdir(d) if f.endswith((".svg", ".png")))
    return []


def clamp(child: Gtk.Widget, width: int = 560) -> Adw.Clamp:
    return Adw.Clamp(maximum_size=width, child=child, margin_top=24, margin_bottom=24,
                     margin_start=24, margin_end=24)


def page(title: str, tag: str, body: Gtk.Widget, footer: Gtk.Widget | None = None,
         can_pop: bool = True) -> Adw.NavigationPage:
    view = Adw.ToolbarView()
    header = Adw.HeaderBar(show_title=False)
    view.add_top_bar(header)
    scroll = Gtk.ScrolledWindow(hscrollbar_policy=Gtk.PolicyType.NEVER, vexpand=True)
    scroll.set_child(clamp(body))
    view.set_content(scroll)
    if footer:
        bar = Gtk.Box(halign=Gtk.Align.CENTER, spacing=12, margin_top=12, margin_bottom=24)
        bar.append(footer)
        view.add_bottom_bar(bar)
    return Adw.NavigationPage(title=title, tag=tag, child=view, can_pop=can_pop)


def heading(title: str, text: str) -> Gtk.Box:
    box = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=8, margin_bottom=12)
    box.append(Gtk.Label(label=title, css_classes=["title-1"], wrap=True, xalign=0))
    if text:
        box.append(Gtk.Label(label=text, css_classes=["dim-label"], wrap=True, xalign=0))
    return box


def pill(label: str, *classes: str) -> Gtk.Button:
    return Gtk.Button(label=label, css_classes=["pill", *classes], width_request=220)


class Installer(Adw.ApplicationWindow):
    def __init__(self, app: Adw.Application, dry_run: bool):
        super().__init__(application=app, title=_("Install HypeOS"), default_width=760, default_height=640)
        self.dry_run = dry_run
        self.disk: logic.Disk | None = None
        self.avatar_file = ""
        self.installing = False
        self.step = "partition"
        self.log: list[str] = []
        self.username_edited = False
        self.hostname_edited = False
        self.chosen = {d.id for d in logic.DESKTOPS if d.included}
        self.session = "hypede"
        self.warnings: list[str] = []

        self.nav = Adw.NavigationView()
        self.set_content(self.nav)
        self.nav.add(self._welcome_page())
        self.connect("close-request", lambda *_a: self.installing)

    def _welcome_page(self) -> Adw.NavigationPage:
        box = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=16, valign=Gtk.Align.CENTER, vexpand=True)
        box.append(Gtk.Image(icon_name="hypede", pixel_size=112, margin_bottom=8))
        box.append(Gtk.Label(label=_("Welcome to HypeOS"), css_classes=["installer-hero"], wrap=True,
                             justify=Gtk.Justification.CENTER))
        box.append(Gtk.Label(
            label=_("Install HypeOS on this computer. It takes about ten minutes and doesn't need the internet."),
            css_classes=["dim-label"], wrap=True, justify=Gtk.Justification.CENTER))
        if "ALPHA" in __version__.upper() or "BETA" in __version__.upper():
            warn = Gtk.Box(spacing=12, css_classes=["installer-warning"], margin_top=8)
            warn.append(Gtk.Image(icon_name="dialog-warning-symbolic", valign=Gtk.Align.START))
            warn.append(Gtk.Label(
                label=_("This is HypeOS %s, a test version. Expect bugs; install it on a computer "
                        "whose disk you can erase.") % __version__,
                wrap=True, xalign=0, hexpand=True))
            box.append(warn)

        buttons = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=12, halign=Gtk.Align.CENTER, margin_top=16)
        start = pill(_("Install HypeOS"), "suggested-action")
        start.connect("clicked", lambda *_a: self._show_disks())
        later = pill(_("Keep trying HypeOS"), "flat")
        later.connect("clicked", lambda *_a: self.close())
        buttons.append(start)
        buttons.append(later)
        box.append(buttons)
        return page(_("Welcome"), "welcome", box)

    def _show_disks(self):
        disks = logic.list_disks()
        if self.dry_run and not disks:
            disks = [logic.Disk("/dev/vda", 64 * 1000 ** 3, "Virtual disk", "virtio"),
                     logic.Disk("/dev/nvme0n1", 512 * 1000 ** 3, "Samsung SSD 980", "nvme", systems=["Windows"])]
        self.nav.push(self._disk_page(disks))

    def _disk_page(self, disks: list[logic.Disk]) -> Adw.NavigationPage:
        box = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=16)
        box.append(heading(_("Where should HypeOS go?"),
                           _("Choose a disk. HypeOS takes the whole disk.")))
        cont = pill(_("Continue"), "suggested-action")
        cont.set_sensitive(False)
        cont.connect("clicked", lambda *_a: self.nav.push(self._account_page()))

        if not disks:
            box.append(Adw.StatusPage(
                icon_name="drive-harddisk-symbolic", title=_("No disk found"),
                description=_("HypeOS needs a disk of at least 8 GB. Add one to this computer or "
                              "virtual machine and start the installer again.")))
            return page(_("Disk"), "disk", box)

        group = Adw.PreferencesGroup()
        first: Gtk.CheckButton | None = None
        for disk in disks:
            check = Gtk.CheckButton(group=first, valign=Gtk.Align.CENTER)
            first = first or check
            row = Adw.ActionRow(title=disk_title(disk), subtitle=disk_subtitle(disk), activatable_widget=check)
            row.add_prefix(check)
            row.add_suffix(Gtk.Image(
                icon_name="drive-removable-media-symbolic" if disk.removable else "drive-harddisk-symbolic"))

            def chosen(button, disk=disk):
                if button.get_active():
                    self.disk = disk
                    cont.set_sensitive(True)
            check.connect("toggled", chosen)
            group.add(row)
        box.append(group)

        warn = Gtk.Box(spacing=12, css_classes=["installer-warning"])
        warn.append(Gtk.Image(icon_name="dialog-warning-symbolic", valign=Gtk.Align.START))
        warn.append(Gtk.Label(label=_("Everything on the chosen disk will be erased: files, partitions and "
                                      "other systems. Copy what you need first."), wrap=True, xalign=0, hexpand=True))
        box.append(warn)
        if len(disks) == 1:
            first.set_active(True)
        return page(_("Disk"), "disk", box, cont)

    def _account_page(self) -> Adw.NavigationPage:
        box = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=16)
        top = Gtk.Box(spacing=20)
        self.avatar = Adw.Avatar(size=80, show_initials=True, valign=Gtk.Align.START)
        top.append(self.avatar)
        intro = heading(_("Who will use this computer?"),
                        _("You sign in with this name and password."))
        intro.set_hexpand(True)
        top.append(intro)
        box.append(top)

        group = Adw.PreferencesGroup()
        self.fullname = Adw.EntryRow(title=_("Your name"))
        self.username = Adw.EntryRow(title=_("Username"))
        self.password = Adw.PasswordEntryRow(title=_("Password"))
        self.password2 = Adw.PasswordEntryRow(title=_("Repeat the password"))
        self.hostname = Adw.EntryRow(title=_("Computer name"))
        for row in (self.fullname, self.username, self.password, self.password2, self.hostname):
            group.add(row)
        box.append(group)
        self.problem = Gtk.Label(css_classes=["error"], wrap=True, xalign=0)
        box.append(self.problem)

        pictures = Gtk.FlowBox(selection_mode=Gtk.SelectionMode.NONE, max_children_per_line=10,
                               min_children_per_line=5, column_spacing=4, row_spacing=4,
                               homogeneous=True)
        group_button: Gtk.ToggleButton | None = None
        for path in avatars():
            try:
                texture = Gdk.Texture.new_from_filename(path)
            except GLib.Error:
                continue
            small = Adw.Avatar(size=40)
            small.set_custom_image(texture)
            button = Gtk.ToggleButton(child=small, css_classes=["flat", "avatar-choice"], group=group_button,
                                      tooltip_text=_("Use this picture"))
            group_button = group_button or button
            button.connect("toggled", self._pick_avatar, path, texture)
            pictures.append(button)
        if group_button:
            pics = Adw.PreferencesGroup(title=_("Picture"),
                                        description=_("You can change it later in Settings."))
            pics.add(pictures)
            box.append(pics)
            group_button.set_active(True)

        self.account_next = pill(_("Continue"), "suggested-action")
        self.account_next.connect("clicked", lambda *_a: self.nav.push(self._desktops_page()))

        self.fullname.connect("changed", self._name_changed)
        self.username.connect("changed", self._username_changed)
        self.hostname.connect("changed", self._hostname_changed)
        for row in (self.password, self.password2):
            row.connect("changed", lambda *_a: self._validate())
        self._validate()
        return page(_("Account"), "account", box, self.account_next)

    def _pick_avatar(self, button, path, texture):
        if not button.get_active():
            return
        self.avatar.set_custom_image(texture)
        out = os.path.join(GLib.get_tmp_dir(), "hypede-installer-avatar.png")
        try:
            texture.save_to_png(out)
            self.avatar_file = out
        except GLib.Error:
            self.avatar_file = ""

    def _name_changed(self, *_a):
        name = self.fullname.get_text()
        self.avatar.set_text(name)
        if not self.username_edited:
            self._set_quietly(self.username, logic.username_from(name), "username")
        if not self.hostname_edited:
            self._set_quietly(self.hostname, logic.hostname_from(self.username.get_text()), "hostname")
        self._validate()

    def _set_quietly(self, row, text, what):
        self._quiet = what
        row.set_text(text)
        self._quiet = None

    def _username_changed(self, *_a):
        if getattr(self, "_quiet", None) != "username":
            self.username_edited = True
            if not self.hostname_edited:
                self._set_quietly(self.hostname, logic.hostname_from(self.username.get_text()), "hostname")
        self._validate()

    def _hostname_changed(self, *_a):
        if getattr(self, "_quiet", None) != "hostname":
            self.hostname_edited = True
        self._validate()

    def _validate(self) -> None:
        user, host = self.username.get_text(), self.hostname.get_text()
        p1, p2 = self.password.get_text(), self.password2.get_text()
        problem = ""
        if user and not logic.valid_username(user):
            problem = _("Username: small Latin letters, digits, “-” and “_”, starting with a letter.")
        elif host and not logic.valid_hostname(host):
            problem = _("Computer name: Latin letters, digits and “-”, no spaces.")
        elif p1 and p2 and p1 != p2:
            problem = _("The passwords don't match.")
        self.problem.set_label(problem)
        self.problem.set_visible(bool(problem))
        for row, bad in ((self.username, user and not logic.valid_username(user)),
                         (self.hostname, host and not logic.valid_hostname(host)),
                         (self.password2, p1 and p2 and p1 != p2)):
            (row.add_css_class if bad else row.remove_css_class)("error")
        ok = (logic.valid_username(user) and logic.valid_hostname(host) and p1 and p1 == p2)
        self.account_next.set_sensitive(bool(ok))

    DESCRIPTIONS = {
        "hypede": N_("Chrome OS–style desktop made for HypeOS"),
        "gnome": N_("The original GNOME desktop"),
        "plasma": N_("Familiar and very customizable, a bit like Windows"),
        "cosmic": N_("New desktop from System76, fast and modern"),
        "cinnamon": N_("Traditional desktop from Linux Mint"),
        "xfce": N_("Light and simple, good for older computers"),
        "hyprland": N_("Tiling with smooth animations, driven by the keyboard"),
        "niri": N_("Windows in an endless scrolling row, driven by the keyboard"),
        "mango": N_("Light tiling compositor in the style of dwm"),
        "openbox": N_("Very light floating windows, set up by hand"),
    }

    def _desktops_page(self) -> Adw.NavigationPage:
        box = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=16)
        box.append(heading(_("Choose your desktops"),
                           _("HypeDE and GNOME are always there. Add others to try them: "
                             "you pick one on the login screen.")))
        included = Adw.PreferencesGroup(title=_("Included"))
        extra = Adw.PreferencesGroup(title=_("Download during installation"),
                                     description=_("Needs an internet connection."))
        self.desktop_checks: dict[str, Gtk.CheckButton] = {}
        for d in logic.DESKTOPS:
            check = Gtk.CheckButton(active=d.id in self.chosen, sensitive=not (d.included or d.aur),
                                    valign=Gtk.Align.CENTER)
            details = [_(self.DESCRIPTIONS[d.id])]
            if d.aur:
                details = [_("Only in the AUR for now: install it later with “yay -S %s”") % d.packages[0]]
            elif d.size_mb:
                details.append(_("about %d MB") % d.size_mb)
            if d.x11:
                details.append("X11")
            row = Adw.ActionRow(title=d.name, subtitle=" · ".join(details), activatable_widget=check)
            row.add_prefix(check)
            if d.aur:
                row.add_suffix(Gtk.Label(label="AUR", css_classes=["dim-label", "caption"]))
            elif d.expert:
                row.add_suffix(Gtk.Label(label=_("for experienced users"), css_classes=["dim-label", "caption"]))
            if d.included:
                row.add_suffix(Gtk.Label(label=_("Included"), css_classes=["dim-label", "caption"]))
            check.connect("toggled", self._desktop_toggled, d.id)
            self.desktop_checks[d.id] = check
            (included if d.included else extra).add(row)
        box.append(included)
        box.append(extra)

        self.offline = Gtk.Box(spacing=12, css_classes=["installer-warning"])
        self.offline.append(Gtk.Image(icon_name="network-offline-symbolic", valign=Gtk.Align.START))
        self.offline.append(Gtk.Label(label=_("No internet connection, so only the included desktops can be "
                                              "installed. Connect in quick settings to add others."),
                                      wrap=True, xalign=0, hexpand=True))
        box.append(self.offline)

        start = Adw.PreferencesGroup()
        self.session_row = Adw.ComboRow(title=_("Start with"),
                                        subtitle=_("The desktop you get after signing in"))
        self.session_row.connect("notify::selected", self._session_changed)
        start.add(self.session_row)
        box.append(start)

        monitor = Gio.NetworkMonitor.get_default()
        monitor.connect("network-changed", lambda *_a: self._network_changed(extra))
        self._network_changed(extra)
        self._update_sessions()

        cont = pill(_("Continue"), "suggested-action")
        cont.connect("clicked", lambda *_a: self.nav.push(self._summary_page()))
        return page(_("Desktops"), "desktops", box, cont)

    def _network_changed(self, extra: Adw.PreferencesGroup):
        online = self.dry_run or Gio.NetworkMonitor.get_default().get_network_available()
        self.offline.set_visible(not online)
        extra.set_sensitive(online)
        if not online:
            for d in logic.DESKTOPS:
                if not d.included:
                    self.desktop_checks[d.id].set_active(False)

    def _desktop_toggled(self, check: Gtk.CheckButton, desktop_id: str):
        (self.chosen.add if check.get_active() else self.chosen.discard)(desktop_id)
        self._update_sessions()

    def _update_sessions(self):
        self._session_ids = [d.id for d in logic.DESKTOPS if d.id in self.chosen]
        names = Gtk.StringList.new([logic.BY_ID[i].name for i in self._session_ids])
        keep = self.session if self.session in self._session_ids else "hypede"
        self._updating = True
        self.session_row.set_model(names)
        self.session_row.set_selected(self._session_ids.index(keep))
        self._updating = False
        self.session = keep

    def _session_changed(self, row, _pspec):
        if getattr(self, "_updating", False):
            return
        index = row.get_selected()
        if 0 <= index < len(getattr(self, "_session_ids", [])):
            self.session = self._session_ids[index]

    def _summary_page(self) -> Adw.NavigationPage:
        box = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=16)
        box.append(heading(_("Ready to install"), _("Check everything once more. After this, the disk is erased.")))
        group = Adw.PreferencesGroup()
        disk = Adw.ActionRow(title=_("Disk"), subtitle=f"{disk_title(self.disk)} · {self.disk.path}")
        disk.add_prefix(Gtk.Image(icon_name="drive-harddisk-symbolic"))
        disk.add_suffix(Gtk.Label(label=_("will be erased"), css_classes=["error"]))
        name = self.fullname.get_text().strip() or self.username.get_text()
        account = Adw.ActionRow(title=_("Account"), subtitle=f"{name} ({self.username.get_text()})")
        small = Adw.Avatar(size=32, text=name, show_initials=True)
        if self.avatar.get_custom_image():
            small.set_custom_image(self.avatar.get_custom_image())
        account.add_prefix(small)
        host = Adw.ActionRow(title=_("Computer name"), subtitle=self.hostname.get_text())
        host.add_prefix(Gtk.Image(icon_name="computer-symbolic"))
        names = ", ".join(logic.BY_ID[i].name for i in (d.id for d in logic.DESKTOPS) if i in self.chosen)
        desk = Adw.ActionRow(title=_("Desktops"),
                             subtitle=_("%s · start with %s") % (names, logic.BY_ID[self.session].name))
        desk.add_prefix(Gtk.Image(icon_name="preferences-desktop-display-symbolic"))
        mb = logic.download_mb(self.chosen)
        if mb:
            desk.add_suffix(Gtk.Label(label=_("about %d MB to download") % mb, css_classes=["dim-label", "caption"]))
        for row in (disk, account, host, desk):
            group.add(row)
        box.append(group)

        go = pill(_("Erase disk and install"), "destructive-action")
        go.connect("clicked", self._confirm)
        return page(_("Summary"), "summary", box, go)

    def _confirm(self, *_a):
        dialog = Adw.AlertDialog(
            heading=_("Erase %s?") % disk_title(self.disk),
            body=_("All files on %s will be deleted. This can't be undone.") % self.disk.path)
        dialog.add_response("cancel", _("Cancel"))
        dialog.add_response("erase", _("Erase and install"))
        dialog.set_response_appearance("erase", Adw.ResponseAppearance.DESTRUCTIVE)
        dialog.set_default_response("cancel")
        dialog.set_close_response("cancel")
        dialog.connect("response", lambda _d, r: r == "erase" and self._install())
        dialog.present(self)

    def _progress_page(self) -> Adw.NavigationPage:
        box = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=18, valign=Gtk.Align.CENTER, vexpand=True)
        loader = Gtk.Overlay(child=ShapeLoader(112), halign=Gtk.Align.CENTER)
        loader.add_overlay(Gtk.Image(icon_name="hypede", pixel_size=56, halign=Gtk.Align.CENTER, valign=Gtk.Align.CENTER))
        box.append(loader)
        box.append(Gtk.Label(label=_("Installing HypeOS"), css_classes=["title-1"]))
        self.bar = Gtk.ProgressBar(show_text=True, margin_top=8)
        box.append(self.bar)
        self.step_label = Gtk.Label(css_classes=["dim-label"])
        box.append(self.step_label)
        self.tip = Gtk.Label(wrap=True, justify=Gtk.Justification.CENTER, margin_top=24, css_classes=["caption"])
        box.append(self.tip)
        return page(_("Installing"), "progress", box, can_pop=False)

    def _step_text(self, step: str) -> str:
        return {
            "partition": _("Preparing the disk…"),
            "copy": _("Copying HypeOS to the disk…"),
            "configure": _("Setting up your account…"),
            "desktops": _("Downloading the other desktops…"),
            "bootloader": _("Making the disk bootable…"),
            "done": _("Done"),
        }.get(step, "")

    TIPS = (
        N_("Press Super to open the launcher. Type to find apps, files and settings, or to calculate."),
        N_("Hold the pointer on a window's maximize button to put it on half or two thirds of the screen."),
        N_("Alt+Tab switches windows; Super+[ and Super+] switch desks."),
        N_("Settings › Personalization: your picture, theme and wallpaper."),
        N_("Ctrl+Shift+Esc opens the Task Manager."),
        N_("Quick settings are in the bottom-right corner, next to the clock."),
    )

    def _install(self):
        self.installing = True
        self.nav.push(self._progress_page())
        self._set_progress("partition", 0)
        tips = list(self.TIPS)
        random.shuffle(tips)
        self._tips = tips
        self._next_tip()
        self._tip_id = GLib.timeout_add_seconds(8, self._next_tip)

        argv = [INSTALL, "--batch", "--disk", self.disk.path, "--user", self.username.get_text(),
                "--host", self.hostname.get_text(), "--fullname", self.fullname.get_text().strip()]
        if self.avatar_file:
            argv += ["--avatar", self.avatar_file]
        packages = logic.packages_for(sorted(self.chosen))
        if packages:
            argv += ["--packages", " ".join(packages)]
        argv += ["--session", logic.BY_ID[self.session].session]
        launcher = Gio.SubprocessLauncher.new(
            Gio.SubprocessFlags.STDIN_PIPE | Gio.SubprocessFlags.STDOUT_PIPE | Gio.SubprocessFlags.STDERR_MERGE)
        if self.dry_run:
            launcher.setenv("HYPEDE_INSTALL_DRY_RUN", "1", True)
        else:
            argv = ["sudo", "-n", *argv]
        try:
            self.proc = launcher.spawnv(argv)
        except GLib.Error as e:
            self._failed(str(e))
            return
        stdin = self.proc.get_stdin_pipe()
        stdin.write_all((self.password.get_text() + "\n").encode(), None)
        stdin.close(None)
        self.error = ""
        self.out = Gio.DataInputStream.new(self.proc.get_stdout_pipe())
        self.out.read_line_async(GLib.PRIORITY_DEFAULT, None, self._on_line)

    def _next_tip(self):
        tip = self._tips.pop(0)
        self._tips.append(tip)
        self.tip.set_label(_("Tip: %s") % _(tip))
        return GLib.SOURCE_CONTINUE

    def _set_progress(self, step: str, percent: int):
        self.step = step
        fraction = logic.overall(step, percent)
        self.bar.set_fraction(fraction)
        self.bar.set_text(f"{round(fraction * 100)} %")
        self.step_label.set_label(self._step_text(step))

    def _on_line(self, stream, result):
        try:
            line, _length = stream.read_line_finish_utf8(result)
        except GLib.Error as e:
            line = None
            self.error = self.error or str(e)
        if line is None:
            self.proc.wait_async(None, self._on_exit)
            return
        self.log.append(line)
        parsed = logic.parse_line(line)
        if parsed:
            kind, value = parsed
            if kind == "STEP":
                self._set_progress(value, 0)
            elif kind == "PROGRESS" and value.isdigit():
                self._set_progress("copy", int(value))
            elif kind == "WARN":
                self.warnings.append(value)
            elif kind == "ERROR":
                self.error = value
        stream.read_line_async(GLib.PRIORITY_DEFAULT, None, self._on_line)

    def _on_exit(self, proc, result):
        proc.wait_finish(result)
        self.installing = False
        GLib.source_remove(self._tip_id)
        try:
            with open(LOG, "w", encoding="utf-8") as f:
                f.write("\n".join(self.log) + "\n")
        except OSError:
            pass
        if proc.get_successful() and self.step == "done":
            self.nav.push(self._done_page())
        else:
            self._failed(self.error or _("The installer stopped with an error."))

    def _done_page(self) -> Adw.NavigationPage:
        box = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=16, valign=Gtk.Align.CENTER, vexpand=True)
        box.append(Gtk.Image(icon_name="object-select-symbolic", pixel_size=48,
                             css_classes=["installer-done-icon"], halign=Gtk.Align.CENTER))
        box.append(Gtk.Label(label=_("HypeOS is installed"), css_classes=["title-1"]))
        box.append(Gtk.Label(label=_("Restart the computer and remove the installation USB drive or disc. "
                                     "Then sign in as %s.") % self.username.get_text(),
                             css_classes=["dim-label"], wrap=True, justify=Gtk.Justification.CENTER))
        if self.warnings:
            warn = Gtk.Box(spacing=12, css_classes=["installer-warning"])
            warn.append(Gtk.Image(icon_name="dialog-warning-symbolic", valign=Gtk.Align.START))
            warn.append(Gtk.Label(label=_("Not everything worked out:") + "\n" + "\n".join(self.warnings),
                                  wrap=True, xalign=0, hexpand=True))
            box.append(warn)
        buttons = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=12, halign=Gtk.Align.CENTER, margin_top=16)
        restart = pill(_("Restart now"), "suggested-action")
        restart.connect("clicked", self._restart)
        later = pill(_("Restart later"), "flat")
        later.connect("clicked", lambda *_a: self.close())
        buttons.append(restart)
        buttons.append(later)
        box.append(buttons)
        return page(_("Done"), "done", box, can_pop=False)

    def _restart(self, *_a):
        if self.dry_run:
            self.close()
            return
        Gio.Subprocess.new(["systemctl", "reboot"], Gio.SubprocessFlags.NONE)

    def _failed(self, message: str):
        self.installing = False
        box = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=16, valign=Gtk.Align.CENTER, vexpand=True)
        box.append(Gtk.Image(icon_name="dialog-error-symbolic", pixel_size=48,
                             css_classes=["installer-error-icon"], halign=Gtk.Align.CENTER))
        box.append(Gtk.Label(label=_("HypeOS wasn't installed"), css_classes=["title-1"]))
        box.append(Gtk.Label(label=message, wrap=True, justify=Gtk.Justification.CENTER))
        box.append(Gtk.Label(label=_("The full log is in %s. Share it in Telegram or Discord, and we'll help.") % LOG,
                             css_classes=["dim-label"], wrap=True, justify=Gtk.Justification.CENTER,
                             selectable=True))
        if self.log:
            view = Gtk.TextView(editable=False, monospace=True, wrap_mode=Gtk.WrapMode.WORD_CHAR)
            view.get_buffer().set_text("\n".join(self.log[-200:]))
            scroll = Gtk.ScrolledWindow(child=view, min_content_height=160)
            box.append(Gtk.Expander(label=_("Details"), child=scroll))
        retry = pill(_("Back to the start"), "suggested-action")
        retry.connect("clicked", lambda *_a: self.nav.pop_to_tag("welcome"))
        self.nav.push(page(_("Error"), "error", box, retry, can_pop=False))


class App(Adw.Application):
    def __init__(self):
        super().__init__(application_id=APP_ID, flags=Gio.ApplicationFlags.HANDLES_COMMAND_LINE)
        self.add_main_option("dry-run", 0, GLib.OptionFlags.NONE, GLib.OptionArg.NONE,
                             "Go through every step without touching any disk", None)
        self.dry_run = False

    def do_command_line(self, command_line):
        self.dry_run = command_line.get_options_dict().contains("dry-run")
        self.activate()
        return 0

    def do_activate(self):
        window = self.get_active_window()
        if not window:
            provider = Gtk.CssProvider()
            provider.load_from_string(CSS)
            Gtk.StyleContext.add_provider_for_display(Gdk.Display.get_default(), provider,
                                                      Gtk.STYLE_PROVIDER_PRIORITY_APPLICATION)
            window = Installer(self, self.dry_run)
        window.present()


def main() -> int:
    localedir = os.environ.get("HYPEDE_LOCALEDIR", "/usr/share/locale")
    try:
        import locale
        locale.setlocale(locale.LC_ALL, "")
    except Exception:  # noqa: BLE001 — без локали работаем по-английски
        pass
    gettext.bindtextdomain("hypede", localedir)
    gettext.textdomain("hypede")
    return App().run(sys.argv)
