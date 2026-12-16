"""Настройка HypeDE помощником."""

import os
import shutil
import subprocess
import tempfile
import unittest

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))))
_schemas = tempfile.mkdtemp(prefix="hypede-schemas-")
shutil.copy(os.path.join(ROOT, "data/schemas/dev.hypede.shell.gschema.xml"), _schemas)
subprocess.run(["glib-compile-schemas", _schemas], check=True)
os.environ["GSETTINGS_SCHEMA_DIR"] = _schemas
os.environ["GSETTINGS_BACKEND"] = "memory"

from hypede_assistant import tweaks  # noqa: E402


class InterpretTest(unittest.TestCase):
    def test_common_requests(self):
        cases = {
            "Сделай тёмную тему": {"dark-style": "dark"},
            "выключи тёмную тему": {"dark-style": "light"},
            "Поставь полку слева": {"shelf-position": "left"},
            "move the dock to the right": {"shelf-position": "right"},
            "Скрой полку": {"shelf-autohide": True},
            "не прячь полку": {"shelf-autohide": False},
            "включи ночной свет": {"night-light": True},
            "Turn off night light": {"night-light": False},
            "зелёный акцент": {"accent-color": "green"},
            "включи жидкое стекло": {"liquid-glass": True},
            "выключи анимации": {"animations": False},
            "часы в 12-часовом формате": {"clock-format": "12h"},
            "сделай шрифт крупнее": {"text-scale": 1.25},
            "лаунчер на весь экран": {"launcher-style": "fullscreen"},
            "кнопки окна слева как в macOS": {"window-buttons": "left"},
            "убери снег": {"snow": "never"},
        }
        for text, expected in cases.items():
            with self.subTest(text=text):
                self.assertEqual(tweaks.interpret(text), expected)

    def test_unrelated_text(self):
        self.assertEqual(tweaks.interpret("Какая погода в Киеве?"), {})
        self.assertEqual(tweaks.interpret("Напиши письмо начальнику"), {})


class ValidateTest(unittest.TestCase):
    def test_valid_shell_changes(self):
        changes, errors = tweaks.validate(tweaks.proposal_from(
            '{"hypede": {"set": {"shelf-position": "left", "shelf-autohide": "on", "shelf-size": 60}}}'))
        self.assertEqual(errors, [])
        self.assertEqual({c.tweak.name: c.new.unpack() for c in changes},
                         {"shelf-position": "left", "shelf-autohide": True, "shelf-size": 60})

    def test_rejects_bad_values_and_unknown_keys(self):
        changes, errors = tweaks.validate({
            "shelf-position": "diagonal",
            "shelf-size": 500,
            "accent-custom": "red",
            "web-search-url": "http://evil",
            "launcher-hidden-apps": ["x"],
        })
        self.assertEqual(changes, [])
        self.assertEqual(len(errors), 5)

    def test_apply_and_revert(self):
        changes, _ = tweaks.validate({"liquid-glass": True, "shelf-style": "dock"})
        self.assertEqual([c.tweak.name for c in changes], ["liquid-glass", "shelf-style"])
        undo = tweaks.apply(changes)
        self.assertTrue(tweaks.current(tweaks.CATALOG["liquid-glass"]))
        self.assertEqual(tweaks.current(tweaks.CATALOG["shelf-style"]), "floating")
        tweaks.revert(undo)
        self.assertFalse(tweaks.current(tweaks.CATALOG["liquid-glass"]))
        self.assertEqual(tweaks.current(tweaks.CATALOG["shelf-style"]), "full")

    def test_no_op_is_dropped(self):
        changes, errors = tweaks.validate({"shelf-position": "bottom"})
        self.assertEqual((changes, errors), ([], []))

    def test_catalog_text_lists_values(self):
        text = tweaks.catalog_text(ru=False)
        self.assertIn("- shelf-position: Shelf position [bottom|left|right|top] (now: bottom)", text)
        self.assertIn("shelf-autohide", text)


if __name__ == "__main__":
    unittest.main()
