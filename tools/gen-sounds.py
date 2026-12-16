#!/usr/bin/env python3
"""Синтезирует звуковую тему HypeDE."""

from pathlib import Path
import subprocess
import sys
import wave

import numpy as np

RATE = 48000
ROOT = Path(__file__).resolve().parent.parent
OUT = ROOT / "data/sounds/hypede"
PEAK = 0.5


def rng():
    return np.random.default_rng(7)


def note(name: str) -> float:
    names = {"C": -9, "C#": -8, "D": -7, "D#": -6, "E": -5, "F": -4, "F#": -3,
             "G": -2, "G#": -1, "A": 0, "A#": 1, "B": 2}
    octave = int(name[-1])
    return 440.0 * 2 ** ((names[name[:-1]] + (octave - 4) * 12) / 12)


def t(duration: float) -> np.ndarray:
    return np.arange(int(RATE * duration)) / RATE


def attack(signal: np.ndarray, seconds: float) -> np.ndarray:
    """Мягкое нарастание по косинусу — без щелчка в начале."""
    n = min(len(signal), max(1, int(RATE * seconds)))
    signal[:n] *= 0.5 - 0.5 * np.cos(np.linspace(0, np.pi, n))
    return signal


def filtered(signal: np.ndarray, low: float = 0, high: float = 0, order: int = 2) -> np.ndarray:
    """Полосовой фильтр в частотной области (АЧХ Баттерворта, нулевая фаза)."""
    n = len(signal)
    pad = 1 << int(np.ceil(np.log2(n + RATE // 10)))
    spec = np.fft.rfft(signal, pad)
    f = np.fft.rfftfreq(pad, 1 / RATE)
    gain = np.ones_like(f)
    if high:
        gain /= np.sqrt(1 + (f / high) ** (2 * order))
    if low:
        gain /= np.sqrt(1 + (low / np.maximum(f, 1e-3)) ** (2 * order))
    return np.fft.irfft(spec * gain, pad)[:n]


def noise(duration: float, gen) -> np.ndarray:
    return gen.uniform(-1, 1, int(RATE * duration))


def strike(duration: float, gen, low=800, high=3500, length=0.003) -> np.ndarray:
    """Шумовой удар молоточка: 2–3 мс, полоса 1–4 кГц."""
    x = t(duration)
    return filtered(noise(duration, gen) * np.exp(-x / length), low, high)


def mallet(freq: float, duration: float = 0.9, decay: float = 0.3, soft: float = 0.008) -> np.ndarray:
    """Молоточек по деревянному бруску."""
    x = t(duration)
    out = np.zeros_like(x)
    for ratio, amp, dk in ((1.0, 1.0, decay), (3.93, 0.20, decay / 5), (9.2, 0.035, decay / 25)):
        if freq * ratio < RATE / 2.2:
            out += amp * np.sin(2 * np.pi * freq * ratio * x) * np.exp(-x / dk)
    out += 0.06 * strike(duration, rng())
    return attack(out, soft)


def felt(freq: float, duration: float = 1.6, decay: float = 0.55, soft: float = 0.007) -> np.ndarray:
    """Мягкое фортепиано."""
    x = t(duration)
    out = np.zeros_like(x)
    for n in range(1, 7):
        f = freq * n * np.sqrt(1 + 0.0004 * n * n)
        if f > RATE / 2.2:
            break
        amp = 1 / n ** 1.8
        dk = decay / (1 + 0.7 * (n - 1))
        out += amp * np.exp(-x / dk) * (np.sin(2 * np.pi * f * x) + np.sin(2 * np.pi * f * 1.0012 * x + 0.7)) / 2
    out += 0.04 * strike(duration, rng(), 200, 1200, 0.004)
    return attack(out, soft)


def chord(names, instrument=felt, spread: float = 0.012, **kw) -> list:
    """Аккорд: ноты почти одновременно (разброс как у живой руки)."""
    return [(i * spread, instrument(note(n), **kw), 1 / (1 + 0.15 * i)) for i, n in enumerate(names)]


def sequence(parts, total: float) -> np.ndarray:
    """parts: [(время начала, сигнал, громкость)]."""
    out = np.zeros(int(RATE * total))
    for start, sig, gain in parts:
        i = int(RATE * start)
        j = min(len(out), i + len(sig))
        out[i:j] += gain * sig[: j - i]
    return out


def impulse(seconds: float, seed: int) -> np.ndarray:
    """Синтетический отклик комнаты: затухающий шум, RT60 = seconds."""
    x = t(seconds * 1.2)
    ir = np.random.default_rng(seed).standard_normal(len(x)) * 10 ** (-3 * x / seconds)
    ir = filtered(ir, 120, 5000)
    ir[: int(RATE * 0.008)] = 0
    return ir / np.sqrt(np.sum(ir ** 2))


def room(signal: np.ndarray, mix: float = 0.16, rt60: float = 0.5) -> np.ndarray:
    """Прямой звук в центре и отражения, разные в левом и правом канале."""
    n = len(signal) + int(RATE * rt60 * 0.5)
    dry = np.pad(signal, (0, n - len(signal)))
    out = np.stack([dry, dry], axis=1)
    for ch, seed in ((0, 11), (1, 23)):
        ir = impulse(rt60, seed)
        size = 1 << int(np.ceil(np.log2(len(signal) + len(ir))))
        wet = np.fft.irfft(np.fft.rfft(signal, size) * np.fft.rfft(ir, size), size)[:n]
        out[:, ch] += mix * wet
    return out


def _k_weight(f: np.ndarray) -> np.ndarray:
    """Квадрат АЧХ K-фильтра BS.1770 (коэффициенты для 48 кГц)."""
    z = np.exp(-2j * np.pi * f / RATE)
    stage = lambda b, a: (b[0] + b[1] * z + b[2] * z ** 2) / (a[0] + a[1] * z + a[2] * z ** 2)
    h = stage((1.53512485958697, -2.69169618940638, 1.19839281085285), (1, -1.69065929318241, 0.73248077421585))
    h *= stage((1, -2, 1), (1, -1.99004745483398, 0.99007225036621))
    return np.abs(h) ** 2


def loudness(signal: np.ndarray) -> float:
    """Громкость звучащей части в LUFS: до момента, когда звук стих на 40 дБ."""
    mono = signal.mean(axis=1) if signal.ndim == 2 else signal
    level = np.abs(mono)
    loud = np.nonzero(level > level.max() * 0.01)[0]
    part = signal[: max(loud[-1] + 1, int(RATE * 0.05))]
    channels = part.T if part.ndim == 2 else [part]
    power = 0.0
    for ch in channels:
        spec = np.fft.rfft(ch)
        f = np.fft.rfftfreq(len(ch), 1 / RATE)
        power += np.sum(np.abs(spec) ** 2 * _k_weight(f)) / len(ch) ** 2 * 2
    return -0.691 + 10 * np.log10(max(power, 1e-12))


def finish(signal: np.ndarray, lufs: float = -23.0) -> np.ndarray:
    """Громкость по LUFS, пик не выше −6 дБFS, плавный хвост."""
    if signal.ndim == 1:
        signal = np.stack([signal, signal], axis=1)
    signal = signal * 10 ** ((lufs - loudness(signal)) / 20)
    signal *= min(1.0, PEAK / np.max(np.abs(signal)))
    fade = min(int(RATE * 0.03), len(signal) // 4)
    signal[-fade:] *= np.linspace(1, 0, fade)[:, None]
    return signal


SOUNDS = {}


def sound(*names):
    def register(func):
        for name in names:
            SOUNDS[name] = func
        return func
    return register


# Сеанс

@sound("desktop-login", "service-login")
def _login():
    parts = chord(["C4", "E4", "G4", "C5"], felt, 0.015, duration=2.2, decay=0.8, soft=0.04)
    parts.append((0.12, mallet(note("G5"), 1.2, 0.35), 0.18))
    return finish(room(sequence(parts, 2.3), 0.2, 0.6), -20)


@sound("desktop-logout", "service-logout")
def _logout():
    parts = chord(["F3", "A3", "C4"], felt, 0.02, duration=1.6, decay=0.6, soft=0.03)
    return finish(room(sequence(parts, 1.7)), -24)


# Уведомления и диалоги

@sound("message-new-instant", "message")
def _message():
    parts = [(0, mallet(note("G5"), 0.7, 0.22), 0.8), (0.075, mallet(note("D5"), 0.8, 0.28), 1)]
    return finish(room(sequence(parts, 0.9)), -25)


@sound("bell", "window-attention")
def _bell():
    return finish(room(mallet(note("A5"), 0.6, 0.18)), -26)


@sound("dialog-information")
def _info():
    return finish(room(mallet(note("E5"), 0.7, 0.24)), -25)


@sound("dialog-warning")
def _warning():
    parts = [(0, mallet(note("A4"), 0.5, 0.18), 1), (0.15, mallet(note("A4"), 0.7, 0.22), 0.85)]
    return finish(room(sequence(parts, 0.9)), -23)


@sound("dialog-error", "suspend-error")
def _error():
    parts = [(0, mallet(note("E4"), 0.5, 0.2), 1), (0.14, mallet(note("C#4"), 0.8, 0.28), 1)]
    return finish(room(sequence(parts, 1.0)), -23)


@sound("complete")
def _complete():
    return finish(room(sequence(chord(["C5", "G5"], mallet, 0.01, duration=0.9, decay=0.3), 1.0)), -24)


# Устройства и сеть

@sound("device-added", "network-connectivity-established")
def _added():
    parts = [(0, mallet(note("G4"), 0.6, 0.2), 1), (0.07, mallet(note("D5"), 0.7, 0.24), 0.9)]
    return finish(room(sequence(parts, 0.8)), -25)


@sound("device-removed", "network-connectivity-lost")
def _removed():
    parts = [(0, mallet(note("D5"), 0.6, 0.2), 0.9), (0.07, mallet(note("G4"), 0.7, 0.24), 1)]
    return finish(room(sequence(parts, 0.8)), -25)


# Питание

def _charge(names, lufs):
    gen = rng()
    x = t(0.25)
    swish = filtered(noise(0.25, gen) * np.sin(np.pi * x / 0.25) ** 2, 300, 1800)
    y = t(0.8)
    sparks = filtered(noise(0.8, gen) * np.exp(-y / 0.25) * (1 - np.exp(-y / 0.05)), 4000, 9000)
    parts = [(0, swish, 0.05), (0.14, sparks, 0.012)]
    parts += [(0.12 + s, sig, g) for s, sig, g in chord(names, felt, 0.018, duration=2.0, decay=0.75, soft=0.05)]
    return finish(room(sequence(parts, 2.2), 0.2, 0.6), lufs)


@sound("hypede-charge-high", "power-plug")
def _charge_high():
    return _charge(["G3", "B3", "D4", "G4"], -23)


@sound("hypede-charge-medium")
def _charge_medium():
    return _charge(["G3", "B3", "D4"], -24)


@sound("hypede-charge-low")
def _charge_low():
    return _charge(["G3", "D4"], -25)


@sound("power-unplug")
def _unplug():
    parts = chord(["D4", "G3"], felt, 0.03, duration=1.2, decay=0.45, soft=0.02)
    return finish(room(sequence(parts, 1.3)), -27)


@sound("battery-low")
def _battery():
    parts = [(i * 0.12, mallet(note(n), 0.7, 0.24), 1 - 0.1 * i) for i, n in enumerate(["E5", "C5", "A4"])]
    return finish(room(sequence(parts, 1.1)), -22)


# Короткие служебные звуки

@sound("audio-volume-change")
def _volume():
    x = t(0.025)
    click = filtered(noise(0.025, rng()) * np.exp(-x / 0.003), 200, 2500)
    body = np.sin(2 * np.pi * 300 * x) * np.exp(-x / 0.006)
    return finish(attack(0.6 * click + body, 0.001), -34)


@sound("screen-capture", "camera-shutter")
def _capture():
    gen = rng()
    x = t(0.05)
    click = lambda: attack(filtered(noise(0.05, gen) * np.exp(-x / 0.006), 300, 3000)
                           + 0.5 * np.sin(2 * np.pi * 220 * x) * np.exp(-x / 0.01), 0.001)
    return finish(room(sequence([(0, click(), 1), (0.075, click(), 0.7)], 0.2), 0.1), -26)


@sound("trash-empty")
def _trash():
    x = t(0.5)
    sig = noise(0.5, rng()) * np.exp(-x / 0.12) * (1 - np.exp(-x / 0.015))
    return finish(room(filtered(sig, 150, 1600), 0.1), -28)


# Свои звуки HypeDE

@sound("hypede-lock")
def _lock():
    x = t(0.3)
    thock = attack(np.sin(2 * np.pi * 150 * x) * np.exp(-x / 0.05), 0.004)
    parts = [(0, thock, 0.6), (0.01, mallet(note("G4"), 0.6, 0.2), 0.7)]
    return finish(room(sequence(parts, 0.7)), -26)


@sound("hypede-unlock")
def _unlock():
    return finish(room(sequence(chord(["C5", "G5"], mallet, 0.02, duration=0.8, decay=0.25), 0.9)), -26)


@sound("hypede-type")
def _type():
    x = t(0.03)
    tick = filtered(noise(0.03, rng()) * np.exp(-x / 0.004), 150, 1200)
    return finish(attack(tick, 0.002), -46)


@sound("hypede-swoosh")
def _swoosh():
    x = t(1.0)
    shape = np.sin(np.pi * x) ** 2
    return finish(filtered(noise(1.0, rng()) * shape, 150, 700), -40)


def write_wav(path: Path, samples: np.ndarray) -> None:
    data = (np.clip(samples, -1, 1) * 32767).astype("<i2")
    with wave.open(str(path), "wb") as w:
        w.setnchannels(2)
        w.setsampwidth(2)
        w.setframerate(RATE)
        w.writeframes(data.tobytes())


INDEX = """[Sound Theme]
Name=HypeDE
Comment=Soft system sounds for HypeDE
Inherits=freedesktop
Directories=stereo

[stereo]
OutputProfile=stereo
"""

CODECS = {"--flac": ("flac", ["-c:a", "flac"]), "--wav": ("wav", None)}


def main() -> int:
    ext, codec = next((CODECS[a] for a in sys.argv[1:] if a in CODECS), ("oga", ["-c:a", "libvorbis", "-q:a", "4"]))
    folder = OUT / "stereo"
    folder.mkdir(parents=True, exist_ok=True)
    for old in folder.iterdir():
        old.unlink()
    for name, func in SOUNDS.items():
        wav = folder / f"{name}.wav"
        write_wav(wav, func())
        if codec:
            subprocess.run(["ffmpeg", "-loglevel", "error", "-y", "-i", str(wav), *codec,
                            str(folder / f"{name}.{ext}")], check=True)
            wav.unlink()
    (OUT / "index.theme").write_text(INDEX)
    print(f"звуков: {len(SOUNDS)} → {folder.relative_to(ROOT)}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
