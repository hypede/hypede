import os
import shutil
import tempfile
import unittest
from unittest import mock

from hypede_files import appimages


class NamesTest(unittest.TestCase):
    def test_app_name_from_file_name(self):
        self.assertEqual(appimages.app_name("Obsidian-1.5.3.AppImage"), "Obsidian")
        self.assertEqual(appimages.app_name("/x/Telegram_Desktop-x86_64.AppImage"), "Telegram Desktop")
        self.assertEqual(appimages.app_name("Modrinth App_0.8.9_amd64.AppImage"), "Modrinth App")
        self.assertEqual(appimages.app_name("cool.appimage"), "cool")
        self.assertEqual(appimages.app_name("1.0.AppImage"), "1.0")

    def test_exec_quoting(self):
        self.assertEqual(appimages.exec_quote("/opt/app.AppImage"), "/opt/app.AppImage")
        self.assertEqual(appimages.exec_quote("/home/me/My App.AppImage"), '"/home/me/My App.AppImage"')
        self.assertEqual(appimages.exec_quote('/a/"$b`\\.AppImage'), '"/a/\\"\\$b\\`\\\\.AppImage"')
        self.assertEqual(appimages.exec_quote("/a/100%.AppImage"), "/a/100%%.AppImage")

    def test_entry_id_depends_on_path(self):
        a = appimages.entry_id("/a/x.AppImage")
        self.assertTrue(a.startswith(appimages.PREFIX) and a.endswith(".desktop"))
        self.assertNotEqual(a, appimages.entry_id("/b/x.AppImage"))

    def test_read_entry_only_main_group(self):
        text = "[Desktop Entry]\nName=Foo\nName[ru]=Фу\nIcon=foo\n[Desktop Action new]\nName=New\n"
        self.assertEqual(appimages.read_entry(text), {"Name": "Foo", "Name[ru]": "Фу", "Icon": "foo"})

    def test_compose_keeps_names_and_points_to_file(self):
        meta = {"Name": "Foo", "Name[ru]": "Фу", "Exec": "AppRun %U", "StartupWMClass": "foo-app",
                "Icon": "foo", "X-AppImage-Version": "1"}
        text = appimages.compose("/home/me/My App.AppImage", meta, "/icons/x.png", False, "1-2")
        entry = appimages.read_entry(text)
        self.assertEqual(entry["Name"], "Foo")
        self.assertEqual(entry["Name[ru]"], "Фу")
        self.assertEqual(entry["StartupWMClass"], "foo-app")
        self.assertEqual(entry["Exec"], '"/home/me/My App.AppImage" %U')
        self.assertEqual(entry["TryExec"], "/home/me/My App.AppImage")
        self.assertEqual(entry["Icon"], "/icons/x.png")
        self.assertNotIn("X-AppImage-Version", entry)
        fallback = appimages.read_entry(appimages.compose("/a/Tool-2.0.AppImage", {}, "", True, "s"))
        self.assertEqual(fallback["Name"], "Tool")
        self.assertEqual(fallback["Icon"], "application-x-executable")
        self.assertEqual(fallback["Exec"], "env APPIMAGE_EXTRACT_AND_RUN=1 /a/Tool-2.0.AppImage %U")


class IntegrateTest(unittest.TestCase):
    """integrate() с подменённой распаковкой: «AppImage» — каталог-образец."""

    def setUp(self):
        self.tmp = tempfile.mkdtemp()
        self.image = os.path.join(self.tmp, "Foo-1.0-x86_64.AppImage")
        with open(self.image, "wb") as f:
            f.write(b"\x7fELF\x02\x01\x01\x00AI\x02" + b"\0" * 64)
        self.content = os.path.join(self.tmp, "content")
        os.makedirs(os.path.join(self.content, "usr/share/icons"))
        with open(os.path.join(self.content, "foo.desktop"), "w") as f:
            f.write("[Desktop Entry]\nType=Application\nName=Foo Editor\nExec=foo\nIcon=foo\n"
                    "StartupWMClass=FooEditor\n")
        with open(os.path.join(self.content, "usr/share/icons/foo.png"), "wb") as f:
            f.write(b"\x89PNG\r\n\x1a\nfake")
        os.symlink("usr/share/icons/foo.png", os.path.join(self.content, ".DirIcon"))
        self.calls = []

        def fake_extract(path, pattern, cwd):
            self.calls.append(pattern)
            root = os.path.join(cwd, "squashfs-root")
            os.makedirs(root, exist_ok=True)
            import fnmatch
            for dirpath, dirnames, filenames in os.walk(self.content):
                for name in dirnames + filenames:
                    full = os.path.join(dirpath, name)
                    rel = os.path.relpath(full, self.content)
                    if not fnmatch.fnmatch(rel, pattern):
                        continue
                    target = os.path.join(root, rel)
                    os.makedirs(os.path.dirname(target), exist_ok=True)
                    if os.path.islink(full):
                        if not os.path.lexists(target):
                            os.symlink(os.readlink(full), target)
                    elif os.path.isfile(full):
                        shutil.copy(full, target)
        self.patch = mock.patch.object(appimages, "_extract", fake_extract)
        self.patch.start()

    def tearDown(self):
        self.patch.stop()
        shutil.rmtree(self.tmp)

    def test_entry_with_name_icon_and_class(self):
        data = os.path.join(self.tmp, "data")
        desktop = appimages.integrate(self.image, False, data)
        self.assertEqual(os.path.dirname(desktop), os.path.join(data, "applications"))
        with open(desktop, encoding="utf-8") as f:
            entry = appimages.read_entry(f.read())
        self.assertEqual(entry["Name"], "Foo Editor")
        self.assertEqual(entry["StartupWMClass"], "FooEditor")
        self.assertTrue(entry["Icon"].endswith(".png") and os.path.isfile(entry["Icon"]))
        self.assertEqual(entry["Exec"], self.image + " %U")
        self.calls.clear()
        self.assertEqual(appimages.integrate(self.image, False, data), desktop)
        self.assertEqual(self.calls, [])

    def test_not_type2_gets_a_plain_entry(self):
        with open(self.image, "wb") as f:
            f.write(b"\x7fELF\x02\x01\x01\x00AI\x01" + b"\0" * 64)
        desktop = appimages.integrate(self.image, False, os.path.join(self.tmp, "data"))
        with open(desktop, encoding="utf-8") as f:
            entry = appimages.read_entry(f.read())
        self.assertEqual(entry["Name"], "Foo")
        self.assertEqual(self.calls, [])


if __name__ == "__main__":
    unittest.main()
