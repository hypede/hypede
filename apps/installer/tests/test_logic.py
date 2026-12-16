import json
import unittest

from hypede_installer import logic

GB = 1024 ** 3


def lsblk(*devices):
    return json.dumps({"blockdevices": list(devices)})


class Names(unittest.TestCase):
    def test_username_from_cyrillic(self):
        self.assertEqual(logic.username_from("Анна Петрова"), "anna")
        self.assertEqual(logic.username_from("Щука"), "shchuka")
        self.assertEqual(logic.username_from("Їжак"), "yizhak")

    def test_username_from_latin_and_digits(self):
        self.assertEqual(logic.username_from("  Max Power "), "max")
        self.assertEqual(logic.username_from("42"), "u42")
        self.assertEqual(logic.username_from(""), "")
        self.assertEqual(logic.username_from("Root"), "")

    def test_validation(self):
        self.assertTrue(logic.valid_username("anna"))
        self.assertFalse(logic.valid_username("Anna"))
        self.assertFalse(logic.valid_username("root"))
        self.assertFalse(logic.valid_username("1anna"))
        self.assertTrue(logic.valid_hostname("anna-pc"))
        self.assertFalse(logic.valid_hostname("-pc"))
        self.assertFalse(logic.valid_hostname("anna pc"))
        self.assertEqual(logic.hostname_from("anna"), "anna-pc")


class Disks(unittest.TestCase):
    def test_filters_small_readonly_zram_and_boot(self):
        out = lsblk(
            {"name": "sda", "path": "/dev/sda", "type": "disk", "ro": False, "size": 500 * GB,
             "model": "Samsung SSD ", "tran": "sata", "rm": False,
             "children": [{"fstype": "ntfs", "label": "Windows"}, {"fstype": "vfat"}]},
            {"name": "sdb", "path": "/dev/sdb", "type": "disk", "ro": False, "size": 32 * GB,
             "model": "USB", "tran": "usb", "rm": True},
            {"name": "sdc", "path": "/dev/sdc", "type": "disk", "ro": False, "size": 4 * GB},
            {"name": "sr0", "path": "/dev/sr0", "type": "rom", "ro": False, "size": 900 * GB},
            {"name": "zram0", "path": "/dev/zram0", "type": "disk", "ro": False, "size": 16 * GB},
            {"name": "sdd", "path": "/dev/sdd", "type": "disk", "ro": True, "size": 64 * GB},
            {"name": "nvme0n1", "path": "/dev/nvme0n1", "type": "disk", "ro": False, "size": 1000 * GB,
             "children": [{"fstype": "ext4"}, {"fstype": "crypto_LUKS", "children": [{"fstype": "btrfs"}]}]},
        )
        disks = logic.parse_disks(out, boot_disk="/dev/sdb")
        self.assertEqual([d.path for d in disks], ["/dev/sda", "/dev/nvme0n1"])
        self.assertEqual(disks[0].model, "Samsung SSD")
        self.assertEqual(disks[0].systems, ["Windows"])
        self.assertEqual(disks[1].systems, ["Linux"])


class Desktops(unittest.TestCase):
    def test_catalog(self):
        ids = [d.id for d in logic.DESKTOPS]
        self.assertEqual(len(ids), len(set(ids)))
        for d in logic.DESKTOPS:
            self.assertTrue(d.included or d.packages, d.id)
        self.assertEqual(logic.packages_for(["hypede", "gnome"]), [])
        self.assertEqual(logic.packages_for(["mango"]), [])
        self.assertEqual(logic.packages_for(["xfce", "openbox"]).count("xorg-server"), 1)
        self.assertEqual(logic.download_mb(["gnome", "niri"]), logic.BY_ID["niri"].size_mb)


class Progress(unittest.TestCase):
    def test_overall(self):
        self.assertEqual(logic.overall("partition"), 0)
        self.assertAlmostEqual(logic.overall("copy", 0), 0.03)
        self.assertAlmostEqual(logic.overall("copy", 50), 0.39)
        self.assertAlmostEqual(logic.overall("copy", 100), 0.75)
        self.assertAlmostEqual(logic.overall("desktops"), 0.80)
        self.assertEqual(logic.overall("done"), 1)

    def test_parse_line(self):
        self.assertEqual(logic.parse_line("STEP copy"), ("STEP", "copy"))
        self.assertEqual(logic.parse_line("PROGRESS 42"), ("PROGRESS", "42"))
        self.assertEqual(logic.parse_line("ERROR Нет диска"), ("ERROR", "Нет диска"))
        self.assertEqual(logic.parse_line("WARN Нет в репозиториях: mangowc"), ("WARN", "Нет в репозиториях: mangowc"))
        self.assertIsNone(logic.parse_line("grub-install: Installation finished."))


if __name__ == "__main__":
    unittest.main()
