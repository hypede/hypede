"""Категории значков файлов (hypede_files.filetypes)."""

import unittest

from hypede_files.filetypes import CATEGORIES, classify, extension_label


class ClassifyTest(unittest.TestCase):
    def test_by_extension(self):
        cases = {
            "отчёт.pdf": "pdf", "letter.docx": "document", "budget.xlsx": "spreadsheet",
            "slides.pptx": "presentation", "photo.JPG": "image", "logo.svg": "drawing",
            "movie.mp4": "video", "song.mp3": "audio", "backup.tar.gz": "archive",
            "archive.zip": "archive", "script.py": "code", "style.css": "code",
            "index.html": "web", "data.json": "data", "setup.sh": "script", "app.AppImage": "script",
            "notes.txt": "text", "readme.md": "text", "font.ttf": "font", "disk.iso": "disk",
            "app.apk": "android", "book.epub": "ebook", "id_ed25519.pub": "key",
            "model.stl": "model", "base.sqlite": "database", "film.srt": "subtitles",
        }
        for name, expected in cases.items():
            with self.subTest(name=name):
                self.assertEqual(classify(None, name), expected)

    def test_by_content_type_when_extension_is_unknown(self):
        self.assertEqual(classify("application/pdf", "scan"), "pdf")
        self.assertEqual(classify("image/png", "screenshot"), "image")
        self.assertEqual(classify("text/x-python3", "manage"), "code")
        self.assertEqual(classify("text/plain", "LICENSE"), "text")
        self.assertEqual(classify("application/x-executable", "hypede-auth"), "script")
        self.assertEqual(classify("application/octet-stream", "blob"), "unknown")
        self.assertEqual(classify(None, "Makefile"), "unknown")

    def test_every_category_has_colors(self):
        for name in ("pdf", "unknown", "code"):
            glyph, light, dark = CATEGORIES[name]
            self.assertTrue(glyph and light.startswith("#") and dark.startswith("#"))
        self.assertEqual(set(classify(None, f"x.{e}") for e in ("py",)) - set(CATEGORIES), set())

    def test_labels(self):
        self.assertEqual(extension_label("script.py"), "PY")
        self.assertEqual(extension_label("budget.xlsx"), "XLSX")
        self.assertEqual(extension_label("backup.tar.gz"), "GZ")
        self.assertIsNone(extension_label("app.AppImage"))
        self.assertIsNone(extension_label("Makefile"))
        self.assertIsNone(extension_label(".bashrc"))


if __name__ == "__main__":
    unittest.main()
