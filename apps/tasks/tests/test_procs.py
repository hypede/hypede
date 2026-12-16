import os
import tempfile
import unittest

from hypede_tasks import procs


class UnitsTest(unittest.TestCase):
    def test_unit_from_cgroup(self):
        text = "0::/user.slice/user-1000.slice/user@1000.service/app.slice/app-gnome-firefox-4242.scope\n"
        self.assertEqual(procs.unit_from_cgroup(text), "app-gnome-firefox-4242.scope")
        self.assertEqual(procs.unit_from_cgroup("0::/user.slice/user-1000.slice/user@1000.service/session.slice/"
                                                "org.gnome.Shell@wayland.service"), "org.gnome.Shell@wayland.service")
        self.assertIsNone(procs.unit_from_cgroup("0::/\n"))

    def test_app_id_from_unit(self):
        self.assertEqual(procs.app_id_from_unit("app-gnome-firefox-4242.scope"), "firefox")
        self.assertEqual(procs.app_id_from_unit(r"app-gnome-org.telegram.desktop-77.scope"), "org.telegram.desktop")
        self.assertEqual(procs.app_id_from_unit(r"app-gnome-dev.hypede.Files-1.scope"), "dev.hypede.Files")
        self.assertEqual(procs.app_id_from_unit(r"app-flatpak-com.discordapp.Discord-1234.scope"),
                         "com.discordapp.Discord")
        self.assertEqual(procs.app_id_from_unit(r"app-gnome-hypede\x2dappimage\x2dabc-5.scope"), "hypede-appimage-abc")
        self.assertEqual(procs.app_id_from_unit(r"app-gnome-org.gnome.Evolution\x2dalarm\x2dnotify@autostart.service"),
                         "org.gnome.Evolution-alarm-notify")
        self.assertIsNone(procs.app_id_from_unit("org.gnome.Shell@wayland.service"))
        self.assertIsNone(procs.app_id_from_unit(None))

    def test_program_name(self):
        self.assertEqual(procs.program_name("python3", ["/usr/bin/python3", "/usr/bin/hypede-files"]), "hypede-files")
        self.assertEqual(procs.program_name("python3", ["python3", "-I", "/opt/x/tool.py", "--x"]), "tool.py")
        self.assertEqual(procs.program_name("Discord", ["/opt/discord/Discord", "--type=renderer"]), "Discord")
        self.assertEqual(procs.program_name("kworker", []), "kworker")

    def test_parse_stat_with_odd_names(self):
        fields = " ".join(["S", "1"] + ["0"] * 9 + ["150", "50"] + ["0"] * 30)
        self.assertEqual(procs.parse_stat(f"123 (Web Content) {fields}"), ("Web Content", 200))
        self.assertEqual(procs.parse_stat(f"124 (a) b)) {fields}"), ("a) b)", 200))


class GroupTest(unittest.TestCase):
    def test_apps_by_unit_and_programs_by_name(self):
        unit = "app-gnome-firefox-1.scope"
        shell = "org.gnome.Shell@wayland.service"
        ps = [
            procs.Proc(10, "firefox", ["/usr/lib/firefox/firefox"], unit, 1000, 300 << 20),
            procs.Proc(11, "Web Content", ["/usr/lib/firefox/firefox", "-contentproc"], unit, 500, 200 << 20),
            procs.Proc(20, "gnome-shell", ["/usr/bin/gnome-shell"], shell, 300, 250 << 20),
            procs.Proc(21, "python3", ["python3", "/usr/bin/hypede-desktop"], shell, 100, 90 << 20),
        ]
        previous = {10: 1000 - 4 * procs.CLOCK_TICKS, 11: 500, 20: 300 - procs.CLOCK_TICKS}
        tasks = procs.group(ps, previous, seconds=2, cpus=4)
        by_key = {t.key: t for t in tasks}
        firefox = by_key[f"unit:{unit}"]
        self.assertEqual(firefox.app_id, "firefox")
        self.assertEqual(sorted(firefox.pids), [10, 11])
        self.assertEqual(firefox.memory, 500 << 20)
        self.assertAlmostEqual(firefox.cpu, 50.0)
        self.assertTrue(firefox.can_stop_unit)
        shell_task = by_key[f"program:{shell}:gnome-shell"]
        self.assertAlmostEqual(shell_task.cpu, 12.5)
        self.assertFalse(shell_task.can_stop_unit)
        self.assertIn(f"program:{shell}:hypede-desktop", by_key)
        self.assertEqual(tasks[0].key, f"unit:{unit}")


class ReadProcsTest(unittest.TestCase):
    def test_reads_own_processes(self):
        tmp = tempfile.mkdtemp()
        pid = os.path.join(tmp, "4321")
        os.mkdir(pid)
        fields = " ".join(["S", "1"] + ["0"] * 9 + ["7", "3"] + ["0"] * 30)
        files = {"stat": f"4321 (tool) {fields}", "statm": "100 25 0 0 0 0 0",
                 "cgroup": "0::/user.slice/app.slice/app-gnome-tool-4321.scope\n", "cmdline": "/usr/bin/tool\0--x\0"}
        for name, text in files.items():
            with open(os.path.join(pid, name), "w") as f:
                f.write(text)
        os.mkdir(os.path.join(tmp, "self"))
        [proc] = procs.read_procs(tmp)
        self.assertEqual((proc.pid, proc.comm, proc.ticks, proc.rss), (4321, "tool", 10, 25 * procs.PAGE_SIZE))
        self.assertEqual(proc.unit, "app-gnome-tool-4321.scope")
        self.assertEqual(proc.cmdline, ["/usr/bin/tool", "--x"])

    def test_live_system(self):
        mine = procs.read_procs()
        self.assertTrue(any(p.pid == os.getpid() for p in mine))
        used, total = procs.memory_info()
        self.assertTrue(0 < used <= total)
        busy, all_ticks = procs.cpu_times()
        self.assertTrue(0 <= busy <= all_ticks)


if __name__ == "__main__":
    unittest.main()
