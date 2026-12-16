"""Документ «Студии тем» на временной схеме GSettings."""

import base64
import json
import os
import shutil
import subprocess
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[3]
TMP = Path(tempfile.mkdtemp(prefix="hypede-studio-test-"))
(TMP / "schemas").mkdir()
shutil.copy(ROOT / "data/schemas/dev.hypede.shell.gschema.xml", TMP / "schemas")
(TMP / "schemas/iface.gschema.xml").write_text("""<schemalist>
  <schema id="org.gnome.desktop.interface" path="/org/gnome/desktop/interface/">
    <key name="color-scheme" type="s"><default>'default'</default></key>
  </schema>
  <schema id="org.gnome.desktop.background" path="/org/gnome/desktop/background/">
    <key name="picture-uri" type="s"><default>''</default></key>
    <key name="picture-uri-dark" type="s"><default>''</default></key>
  </schema>
</schemalist>""")
subprocess.run(["glib-compile-schemas", str(TMP / "schemas")], check=True)
os.environ.update(GSETTINGS_SCHEMA_DIR=str(TMP / "schemas"), GSETTINGS_BACKEND="memory",
                  XDG_DATA_HOME=str(TMP / "data"), XDG_DATA_DIRS=str(TMP / "sys"),
                  HYPEDE_THEME_DIR=str(ROOT / "apps/theme"))
(TMP / "sys/hypede").mkdir(parents=True)
shutil.copytree(ROOT / "data/themes", TMP / "sys/hypede/themes")

from hypede_themestudio import model  # noqa: E402


class StudioModelTest(unittest.TestCase):
    def test_fields_know_their_widgets(self):
        f = model.fields()
        kinds = {(x.group, x.name): x.kind for xs in f.values() for x in xs}
        self.assertEqual(kinds[("shelf", "position")], "choice")
        self.assertEqual(kinds[("shelf", "size")], "number")
        self.assertEqual(kinds[("shelf", "blur")], "bool")
        self.assertEqual(kinds[("colors", "accent")], "color")
        self.assertEqual(kinds[("wallpaper", "light")], "media")
        size = next(x for x in f["shelf"] if x.name == "size")
        self.assertEqual(size.range, (36, 96))

    def test_document_round_trip(self):
        doc = model.Document()
        doc.meta("name", "Studio")
        position = next(x for x in model.fields()["shelf"] if x.name == "position")
        doc.set(position, "left")
        self.assertTrue(doc.has(position))
        doc.unset(position)
        self.assertNotIn("shelf", doc.theme)
        doc.set(position, "top")
        wav = TMP / "bell.wav"
        import wave
        with wave.open(str(wav), "wb") as w:
            w.setnchannels(1)
            w.setsampwidth(2)
            w.setframerate(8000)
            w.writeframes(b"\x00\x00" * 400)
        doc.set_sound("bell", wav)
        svg = TMP / "fx.svg"
        svg.write_text('<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 8 8"><rect width="8" height="8"/></svg>')
        self.assertEqual(doc.set_icon("apps", "firefox", svg), "apps/firefox.svg")
        doc.set_css("#panel { color: red; }")
        self.assertEqual(doc.problems(), [])
        ref = doc.install()
        again = model.Document.from_ref(ref)
        self.assertEqual(again.sounds(), {"bell": "bell.wav"})
        self.assertEqual(again.icons(), ["apps/firefox.svg"])
        self.assertIn("color: red", again.css())
        self.assertEqual(again.get(position), "top")
        self.assertEqual(json.loads(again.to_json())["hypede-theme"], 2)
        with self.assertRaises(model.ht.ThemeError):
            doc.set_icon("apps", "../evil", svg)

    def test_media_is_embedded(self):
        doc = model.Document()
        light = next(x for x in model.fields()["wallpaper"] if x.name == "light")
        png = TMP / "w.png"
        png.write_bytes(base64.b64decode(
            "iVBORw0KGgoAAAANSUhEUgAAAAEAAAABCAYAAAAfFcSJAAAADUlEQVR42mNk+M9QDwADhgGAWjR9awAAAABJRU5ErkJggg=="))
        doc.media(light, png)
        self.assertEqual(doc.get(light), "embedded:w.png")
        self.assertTrue(doc.media_bytes(doc.get(light)).startswith(b"\x89PNG"))


if __name__ == "__main__":
    unittest.main()
