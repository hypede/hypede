"""Распознавание архивов для «Распаковать здесь»."""

import unittest

from hypede_files.operations import archive_stem, is_archive


class ArchiveTest(unittest.TestCase):
    def test_is_archive(self):
        for name in ("a.zip", "B.ZIP", "c.tar.gz", "d.tar.zst", "e.7z", "f.rar", "g.tgz", "image.iso"):
            self.assertTrue(is_archive(name), name)
        for name in ("photo.jpg", "notes.txt", "zip", "archive.zip.part"):
            self.assertFalse(is_archive(name), name)

    def test_stem(self):
        self.assertEqual(archive_stem("Photos 2024.tar.gz"), "Photos 2024")
        self.assertEqual(archive_stem("project.zip"), "project")
        self.assertEqual(archive_stem("backup.TAR.XZ"), "backup")
        self.assertEqual(archive_stem(".zip"), ".zip")


if __name__ == "__main__":
    unittest.main()
