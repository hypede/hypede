"""Звуковая тема: пик не выше −6 дБFS и нет «писка» выше 2 кГц."""

from pathlib import Path
import importlib.util
import unittest

try:
    import numpy as np
except ImportError:
    np = None

GEN = Path(__file__).resolve().parent.parent / "gen-sounds.py"


@unittest.skipIf(np is None, "нужен numpy")
class SoundsTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        spec = importlib.util.spec_from_file_location("gen_sounds", GEN)
        cls.gen = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(cls.gen)
        cls.sounds = {}
        for name, func in cls.gen.SOUNDS.items():
            if func not in cls.sounds.values():
                cls.sounds[name] = func
        cls.rendered = {name: func() for name, func in cls.sounds.items()}

    def test_peak(self):
        for name, s in self.rendered.items():
            self.assertLessEqual(np.max(np.abs(s)), self.gen.PEAK + 1e-6, name)

    def test_register(self):
        for name, s in self.rendered.items():
            mono = s.mean(axis=1)
            spec = np.abs(np.fft.rfft(mono))
            freq = np.fft.rfftfreq(len(mono), 1 / self.gen.RATE)[spec.argmax()]
            self.assertLess(freq, 2000, name)

    def test_charge_and_greeting(self):
        for name in ("hypede-charge-high", "hypede-charge-medium", "hypede-charge-low",
                     "audio-volume-change", "hypede-type"):
            self.assertIn(name, self.gen.SOUNDS)
        quiet = self.gen.loudness(self.rendered["hypede-type"])
        self.assertLess(quiet, -40)


if __name__ == "__main__":
    unittest.main()
