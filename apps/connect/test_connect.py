import subprocess
import unittest
from unittest.mock import Mock, call, patch

import connect


class DeviceTests(unittest.TestCase):
    @patch("connect.query")
    def test_multiple_devices(self, query):
        query.side_effect = ["12345678-abcdef\nabcdef12\nabcdef12\n--help", "iPad", "0",
                             "iPhone", "100"]
        self.assertEqual(connect.discover(), [
            ("12345678-abcdef", "iPad", "0"), ("abcdef12", "iPhone", "100")])
        query.assert_any_call("ideviceinfo", "-u", "abcdef12", "-q",
                              "com.apple.mobile.battery", "-k", "BatteryCurrentCapacity")

    @patch("connect.query")
    def test_no_trust_and_invalid_battery(self, query):
        query.side_effect = ["12345678\nabcdef12", None, "iPhone", "101"]
        self.assertEqual(connect.discover(), [
            ("12345678", None, None), ("abcdef12", "iPhone", None)])

    @patch("connect.query", return_value="")
    def test_empty(self, query):
        self.assertEqual(connect.discover(), [])

    @patch("connect.subprocess.check_output")
    def test_usb_errors(self, run):
        for error in (FileNotFoundError(), subprocess.TimeoutExpired("idevice_id", 5),
                      subprocess.CalledProcessError(1, "idevice_id")):
            run.side_effect = error
            self.assertIsNone(connect.discover())

    @patch("connect.shutil.which", side_effect=[None, "/usr/bin/localsend_app"])
    def test_native_localsend(self, which):
        self.assertEqual(connect.localsend(), ["localsend_app"])

    def test_documents_after_mount(self):
        app, folder = Mock(), Mock()
        folder.get_uri.return_value = "afc://abcdef12:3/"
        connect.Connect.mounted(app, folder, None)
        app.launch.assert_called_once_with(["hypede-files", "afc://abcdef12:3/"])

    def test_mount_failure(self):
        app, folder = Mock(), Mock()
        folder.mount_enclosing_volume_finish.side_effect = connect.GLib.Error.new_literal(
            connect.Gio.io_error_quark(), "offline", connect.Gio.IOErrorEnum.NOT_CONNECTED)
        connect.Connect.mounted(app, folder, None)
        app.toast.assert_called_once()
        app.launch.assert_not_called()

    @patch("connect.query")
    def test_network_only(self, query):
        query.side_effect = ["12345678", "iPad", "63"]
        self.assertEqual(connect.discover(network=True), [("12345678", "iPad", "63")])
        self.assertEqual(query.call_args_list, [
            call("idevice_id", "-n"),
            call("ideviceinfo", "-u", "12345678", "-n", "-k", "DeviceName"),
            call("ideviceinfo", "-u", "12345678", "-n", "-q",
                 "com.apple.mobile.battery", "-k", "BatteryCurrentCapacity")])

    @patch("connect.query", side_effect=["12345678", None])
    def test_network_device_locked(self, query):
        self.assertEqual(connect.discover(network=True), [("12345678", None, None)])
        self.assertEqual(query.call_count, 2)


class BluetoothTests(unittest.TestCase):
    def setUp(self):
        self.obj = Mock()
        self.device = Mock()
        self.values = {"Paired": connect.GLib.Variant("b", True),
                       "Connected": connect.GLib.Variant("b", True),
                       "Alias": connect.GLib.Variant("s", "iPhone")}
        self.device.get_cached_property.side_effect = self.values.get
        self.battery = Mock()
        self.battery.get_cached_property.return_value = connect.GLib.Variant("y", 0)
        self.obj.get_interface.side_effect = {"org.bluez.Device1": self.device,
                                              "org.bluez.Battery1": self.battery}.get

    def test_zero_battery_and_disconnect(self):
        self.assertEqual(list(connect.paired_devices([self.obj])), [(self.device, "iPhone", True, 0)])
        self.values["Connected"] = connect.GLib.Variant("b", False)
        self.assertEqual(list(connect.paired_devices([self.obj])), [(self.device, "iPhone", False, None)])

    def test_unpaired(self):
        self.values["Paired"] = connect.GLib.Variant("b", False)
        self.assertEqual(list(connect.paired_devices([self.obj])), [])
        app = Mock(bt_busy=set())
        connect.Connect.change_connection(app, self.device, "Connect")
        self.device.call.assert_not_called()

    def test_no_battery_service(self):
        self.obj.get_interface.side_effect = {"org.bluez.Device1": self.device}.get
        self.assertEqual(list(connect.paired_devices([self.obj])), [(self.device, "iPhone", True, None)])

    def test_repeated_click(self):
        app = Mock(bt_busy=set())
        for _ in range(2):
            connect.Connect.change_connection(app, self.device, "Disconnect")
        self.device.call.assert_called_once_with("Disconnect", None, connect.Gio.DBusCallFlags.NONE,
                                                 30000, None, app.connection_done)
