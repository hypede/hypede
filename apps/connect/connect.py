#!/usr/bin/env python3
"""Hype Connect — устройства Apple в сеансе HypeDE."""
import gettext
import os
import re
import secrets
import shutil
import subprocess
import threading
import tempfile

import gi

gi.require_version("Gtk", "4.0")
gi.require_version("Adw", "1")
from gi.repository import Adw, Gio, GLib, Gtk

import look

_ = gettext.translation("hypede", "/usr/share/locale", fallback=True).gettext


def query(*args):
    try:
        return subprocess.check_output(args, timeout=5, stderr=subprocess.DEVNULL,
                                       encoding="utf-8", errors="replace").strip()
    except (OSError, subprocess.SubprocessError):
        return None


def discover(network=False):
    ids = query("idevice_id", "-n" if network else "-l")
    if ids is None:
        return None
    devices = []
    for uid in dict.fromkeys(ids.splitlines()):
        if not re.fullmatch(r"[a-fA-F0-9][a-fA-F0-9-]{7,63}", uid):
            continue
        info = ("ideviceinfo", "-u", uid)
        if network:
            info += ("-n",)
        name = query(*info, "-k", "DeviceName")
        level = query(*info, "-q", "com.apple.mobile.battery", "-k",
                      "BatteryCurrentCapacity") if name else None
        if not re.fullmatch(r"[0-9]{1,3}", level or "") or int(level) > 100:
            level = None
        devices.append((uid, name, level))
    return devices


def localsend():
    for binary in ("localsend", "localsend_app"):
        if shutil.which(binary):
            return [binary]
    app = "org.localsend.localsend_app"
    if shutil.which("flatpak") and any(
            GLib.file_test(f"{folder}/applications/{app}.desktop", GLib.FileTest.EXISTS)
            for folder in [GLib.get_user_data_dir(), *GLib.get_system_data_dirs()]):
        return ["flatpak", "run", app]
    return None


def property_value(proxy, key):
    value = proxy.get_cached_property(key) if proxy else None
    return value.unpack() if value is not None else None


def paired_devices(objects):
    for obj in objects:
        device = obj.get_interface("org.bluez.Device1")
        if not property_value(device, "Paired"):
            continue
        connected = bool(property_value(device, "Connected"))
        battery = obj.get_interface("org.bluez.Battery1")
        level = property_value(battery, "Percentage") if connected else None
        if not isinstance(level, int) or not 0 <= level <= 100:
            level = None
        yield device, property_value(device, "Alias") or _("Bluetooth device"), connected, level


class Connect(Adw.Application):
    def __init__(self):
        super().__init__(application_id="dev.hypede.Connect")
        self.receiver = None
        self.rows = []
        self.bt_rows = []
        self.bt_busy = set()
        self.bluez = None
        self.bt_update = 0
        self.busy = self.pending = False

    def do_startup(self):
        Adw.Application.do_startup(self)
        look.load()

    def do_activate(self):
        if self.get_active_window():
            self.get_active_window().present()
            return
        win = Adw.ApplicationWindow(application=self, title="Hype Connect",
                                    default_width=630, default_height=660)
        toolbar = Adw.ToolbarView()
        header = Adw.HeaderBar()
        self.refresh = Gtk.Button(icon_name="view-refresh-symbolic",
                                  tooltip_text=_("Refresh devices"))
        self.refresh.connect("clicked", self.scan)
        header.pack_end(self.refresh)
        toolbar.add_top_bar(header)
        page = Adw.PreferencesPage()
        wifi = Adw.PreferencesGroup(title=_("On the same Wi-Fi network"))
        page.add(wifi)
        send = localsend()
        self.row(wifi, _("LocalSend"), _("Send and receive files with LocalSend on both devices.")
                 if send else _("Install LocalSend on both devices to exchange files."),
                 _("Open LocalSend") if send else None, lambda: self.launch(send), icon="document-send-symbolic")
        self.air, self.toggle = self.row(
            wifi, _("AirPlay"), "", _("Start mirroring"), self.toggle_air, icon="video-display-symbolic")
        self.reset_air()
        self.network = Adw.PreferencesGroup(title=_("iPhone and iPad · Wi-Fi"))
        page.add(self.network)
        self.bt = Adw.PreferencesGroup(title=_("Bluetooth"))
        page.add(self.bt)
        self.bt_status, _button = self.row(
            self.bt, _("Paired devices"), _("Looking for devices…"), _("Pair device"),
            lambda: self.launch(["hypede-settings", "--page", "bluetooth"]),
            icon="bluetooth-active-symbolic")
        self.usb = Adw.PreferencesGroup(title=_("iPhone and iPad · USB"))
        page.add(self.usb)
        toolbar.set_content(page)
        self.overlay = Adw.ToastOverlay()
        self.overlay.set_child(toolbar)
        win.set_content(self.overlay)
        win.present()
        Gio.DBusObjectManagerClient.new_for_bus(
            Gio.BusType.SYSTEM, Gio.DBusObjectManagerClientFlags.DO_NOT_AUTO_START,
            "org.bluez", "/", None, None, None, self.bluetooth_ready)
        self.monitor = Gio.VolumeMonitor.get()
        for event in ("volume-added", "volume-removed"):
            self.monitor.connect(event, self.scan)
        self.scan()

    def row(self, group, title, subtitle, label=None, callback=None, icon="phone-symbolic"):
        row = Adw.ActionRow(title=title, subtitle=subtitle, use_markup=False)
        button = None
        if label:
            button = Gtk.Button(label=label, valign=Gtk.Align.CENTER)
            button.connect("clicked", lambda *_: callback())
            row.add_suffix(button)
            row.set_activatable_widget(button)
        row.add_prefix(Gtk.Image(icon_name=icon, pixel_size=24))
        group.add(row)
        return row, button

    def bluetooth_ready(self, _source, result):
        try:
            self.bluez = Gio.DBusObjectManagerClient.new_for_bus_finish(result)
        except GLib.Error:
            self.bt_status.set_subtitle(_("Bluetooth unavailable. Check BlueZ and the adapter."))
            return
        for event in ("object-added", "object-removed", "interface-added",
                      "interface-removed", "notify::name-owner"):
            self.bluez.connect(event, self.queue_bluetooth)
        self.bluez.connect("interface-proxy-properties-changed", self.bluetooth_changed)
        self.queue_bluetooth()

    def bluetooth_changed(self, _manager, _obj, _proxy, changed, invalidated):
        keys = {"Powered", "Connected", "Paired", "Alias", "Percentage"}
        if keys.intersection(changed.unpack()) or keys.intersection(invalidated):
            self.queue_bluetooth()

    def queue_bluetooth(self, *_args):
        if not self.bt_update:
            self.bt_update = GLib.idle_add(self.show_bluetooth)

    def show_bluetooth(self):
        self.bt_update = 0
        for row in self.bt_rows:
            self.bt.remove(row)
        self.bt_rows.clear()
        objects = self.bluez.get_objects()
        adapters = [obj.get_interface("org.bluez.Adapter1") for obj in objects]
        if not any(adapters):
            hint = _("Bluetooth unavailable. Check BlueZ and the adapter.")
        elif not any(property_value(adapter, "Powered") for adapter in adapters):
            hint = _("Turn on Bluetooth in Settings.")
        else:
            hint = _("Pair in Settings. Use LocalSend over Wi-Fi for files.")
        self.bt_status.set_subtitle(hint)
        for device, name, connected, level in paired_devices(objects):
            status = _("Connected") if connected else _("Disconnected")
            if level is not None:
                status += " · " + _("Battery · %s%%") % level
            method = "Disconnect" if connected else "Connect"
            row, button = self.row(
                self.bt, name, status, _("Disconnect") if connected else _("Connect"),
                lambda proxy=device, action=method: self.change_connection(proxy, action),
                icon="bluetooth-active-symbolic")
            button.set_sensitive(device.get_object_path() not in self.bt_busy)
            self.bt_rows.append(row)
        return GLib.SOURCE_REMOVE

    def change_connection(self, proxy, method):
        path = proxy.get_object_path()
        if path in self.bt_busy or not property_value(proxy, "Paired"):
            return
        self.bt_busy.add(path)
        self.queue_bluetooth()
        proxy.call(method, None, Gio.DBusCallFlags.NONE, 30000, None, self.connection_done)

    def connection_done(self, proxy, result):
        self.bt_busy.discard(proxy.get_object_path())
        try:
            proxy.call_finish(result)
        except GLib.Error:
            self.overlay.add_toast(Adw.Toast(
                title=_("Bluetooth connection failed. Check the device and supported profiles.")))
        self.queue_bluetooth()

    def scan(self, *_args):
        if self.busy:
            self.pending = True
            return
        self.busy = True
        self.refresh.set_sensitive(False)
        self.usb.set_description(_("Looking for devices…"))
        self.network.set_description(_("Looking for devices…"))
        if self.bluez:
            self.queue_bluetooth()
        threading.Thread(target=self.probe, daemon=True).start()

    def probe(self):
        usb = discover()
        wireless = discover(network=True)
        GLib.idle_add(self.show_devices, usb, wireless)

    def show_devices(self, devices, wireless):
        for group, row in self.rows:
            group.remove(row)
        self.rows.clear()
        self.busy = False
        self.refresh.set_sensitive(True)
        if wireless is None:
            message = _("Wi-Fi discovery unavailable. Check libimobiledevice and the network multiplexer.")
        elif not wireless:
            message = _("No devices found. Battery over Wi-Fi requires USB pairing, Wi-Fi sync and a service such as netmuxd.")
        else:
            message = _("Refresh to update battery levels.")
        self.network.set_description(message)
        for _uid, name, level in wireless or []:
            status = _("Battery · %s%%") % level if level is not None else _("Battery level unavailable")
            if not name:
                status = _("Check pairing and unlock the device.")
            row, _button = self.row(self.network, name or _("Apple device"), status)
            self.rows.append((self.network, row))
        if devices is None:
            hint = _("USB unavailable. Check libimobiledevice and usbmuxd, then refresh.")
        elif not devices:
            hint = _("Connect by USB, unlock the device and tap Trust. Then refresh.")
        else:
            hint = _("Only documents shared by apps are accessible. Refresh to update the battery.")
        self.usb.set_description(hint)
        for uid, name, level in devices or []:
            if not name:
                subtitle = _("Unlock the device, tap Trust and refresh.")
            elif level is None:
                subtitle = _("Battery level unavailable")
            else:
                subtitle = _("Battery · %s%%") % level
            row, _button = self.row(
                self.usb, name or _("Apple device"), subtitle,
                _("Documents") if name else None,
                lambda device=uid: self.open_documents(device))
            self.rows.append((self.usb, row))
        if self.pending:
            self.pending = False
            self.scan()
        return GLib.SOURCE_REMOVE

    def open_documents(self, uid):
        # У gvfs-afc отключено автомонтирование. Порт 3 открывает документы
        # приложений с поддержкой общего доступа, а не корень файловой системы.
        folder = Gio.File.new_for_uri(f"afc://{uid}:3/")
        operation = Gtk.MountOperation.new(self.get_active_window())
        folder.mount_enclosing_volume(Gio.MountMountFlags.NONE, operation, None, self.mounted)

    def mounted(self, folder, result):
        try:
            folder.mount_enclosing_volume_finish(result)
        except GLib.Error as error:
            if not error.matches(Gio.io_error_quark(), Gio.IOErrorEnum.ALREADY_MOUNTED):
                self.toast()
                return
        self.launch(["hypede-files", folder.get_uri()])

    def toast(self):
        self.overlay.add_toast(Adw.Toast(title=_("Could not open. Check the device and required apps.")))

    def launch(self, argv):
        try:
            proc = Gio.Subprocess.new(argv, Gio.SubprocessFlags.NONE)
            proc.wait_check_async(None, self.launched)
        except GLib.Error:
            self.toast()

    def launched(self, proc, result):
        try:
            proc.wait_check_finish(result)
        except GLib.Error:
            self.toast()

    def reset_air(self):
        available = bool(shutil.which("uxplay"))
        self.toggle.set_sensitive(available)
        self.toggle.set_label(_("Start mirroring"))
        self.air.set_subtitle(_("Start the receiver, then choose Hype Connect in Screen Mirroring.")
                              if available else _("Install UxPlay and enable avahi-daemon to mirror the screen."))

    def toggle_air(self):
        if self.receiver:
            self.stop_air()
            self.reset_air()
            return
        pin = str(1000 + secrets.randbelow(9000))
        try:
            # PIN не должен попадать в список процессов и историю команд.
            launcher = Gio.SubprocessLauncher.new(Gio.SubprocessFlags.STDOUT_SILENCE)
            with tempfile.TemporaryFile() as config:
                config.write(f"pin {pin}\n".encode())
                config.seek(0)
                launcher.take_fd(os.dup(config.fileno()), 3)
                self.receiver = launcher.spawnv(
                    ["uxplay", "-rc", "/proc/self/fd/3", "-n", "Hype Connect", "-nh", "-m"])
        except (GLib.Error, OSError):
            self.toast()
            return
        self.receiver.wait_async(None, self.ended)
        self.toggle.set_label(_("Stop mirroring"))
        self.air.set_subtitle(_("Choose Hype Connect in Screen Mirroring. PIN · %s") % pin)

    def ended(self, proc, result):
        proc.wait_finish(result)
        if proc == self.receiver:
            self.receiver = None
            self.reset_air()
            self.air.set_subtitle(_("Receiver stopped. Check Avahi and GStreamer."))

    def stop_air(self):
        if self.receiver:
            self.receiver.force_exit()
            self.receiver.wait(None)
            self.receiver = None

    def do_shutdown(self):
        self.stop_air()
        Adw.Application.do_shutdown(self)


def main():
    return Connect().run()


if __name__ == "__main__":
    raise SystemExit(main())
