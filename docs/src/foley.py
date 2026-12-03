"""Synthesize the film's foley into the voice track, then write docs/film.m4a.

    python docs/src/foley.py

The timeline names each sound slot by start and room (docs/src/timeline.json).
Every sound is generated here as code - no samples, no downloads - mixed under
the Kokoro voice at 24 kHz, and encoded once to AAC 48 kHz with faststart.
Deterministic: the same timeline gives the same mix.
"""
from __future__ import annotations

import json
import subprocess
from pathlib import Path

import numpy as np
import soundfile as sf

HERE = Path(__file__).resolve().parent
DOCS = HERE.parent
RATE = 24000
rng = np.random.default_rng(20261202)


def env(n: int, attack: float = 0.004, decay: float = 0.12) -> np.ndarray:
    t = np.arange(n) / RATE
    a = np.clip(t / attack, 0, 1)
    return a * np.exp(-t / decay)


def click(dur: float = 0.012, amp: float = 0.5) -> np.ndarray:
    n = int(dur * RATE)
    return amp * env(n, 0.001, 0.004) * rng.standard_normal(n)


def tone(freq: float, dur: float, amp: float = 0.25, decay: float = 0.08) -> np.ndarray:
    n = int(dur * RATE)
    t = np.arange(n) / RATE
    return amp * env(n, 0.003, decay) * np.sin(2 * np.pi * freq * t)


def thump(freq: float = 90.0, dur: float = 0.09, amp: float = 0.5) -> np.ndarray:
    n = int(dur * RATE)
    t = np.arange(n) / RATE
    sweep = freq * (1 + 0.8 * np.exp(-t / 0.02))
    return amp * env(n, 0.002, 0.05) * np.sin(2 * np.pi * np.cumsum(sweep) / RATE)


def dtmf_pair(digit: str, dur: float = 0.09) -> np.ndarray:
    rows = {"1": 697, "2": 697, "3": 697, "4": 770, "5": 770, "6": 770, "7": 852, "8": 852, "9": 852, "0": 941}
    cols = {"1": 1209, "2": 1336, "3": 1477, "4": 1209, "5": 1336, "6": 1477, "7": 1209, "8": 1336, "9": 1477, "0": 1336}
    n = int(dur * RATE)
    t = np.arange(n) / RATE
    e = np.minimum(1, np.minimum(t / 0.005, (dur - t) / 0.005))
    return 0.16 * e * (np.sin(2 * np.pi * rows[digit] * t) + np.sin(2 * np.pi * cols[digit] * t))


def build_sound(name: str, room: float) -> np.ndarray:
    n = int(room * RATE)
    out = np.zeros(n, dtype=np.float32)

    def put(sig: np.ndarray, at: float) -> None:
        i = int(at * RATE)
        j = min(n, i + len(sig))
        if i < n:
            out[i:j] += sig[: j - i]

    if name == "send":
        put(click(0.01, 0.6), 0.0)
        put(tone(880, 0.09, 0.22), 0.02)
    elif name == "fields3":
        for k in range(3):
            put(click(0.012, 0.45), k * (room / 3))
    elif name == "stamps14":
        for k in range(14):
            put(thump(85 + 6 * (k % 3), 0.08, 0.4), k * (room / 14))
            put(click(0.008, 0.25), k * (room / 14))
    elif name == "reject":
        nz = int(0.45 * RATE)
        t = np.arange(nz) / RATE
        buzz = 0.18 * np.sign(np.sin(2 * np.pi * 180 * t)) * env(nz, 0.005, 0.35)
        put(buzz.astype(np.float32), 0.0)
    elif name == "typing":
        for k in range(16):
            at = 0.02 + k * (room * 0.72 / 16) + rng.uniform(0, 0.01)
            put(click(0.009, rng.uniform(0.2, 0.4)), at)
        put(thump(120, 0.06, 0.35), room * 0.8)
    elif name == "latch":
        put(click(0.01, 0.6), 0.0)
        put(click(0.01, 0.5), 0.018)
        put(tone(1800, 0.18, 0.12, 0.05), 0.02)
    elif name == "wheelgun":
        for k in range(2):
            at = k * (room / 2)
            nb = int(0.16 * RATE)
            burst = 0.35 * env(nb, 0.005, 0.06) * rng.standard_normal(nb)
            put(burst.astype(np.float32), at)
            put(thump(110, 0.1, 0.3), at + 0.02)
    elif name == "dtmf":
        digits = "0123456789"[: int(round(room / 0.14))] or "0"
        step = room / len(digits)
        for k, d in enumerate(digits):
            put(dtmf_pair(d), k * step)
    elif name == "mismatch":
        put(tone(330, 0.22, 0.18, 0.2), 0.0)
        put(tone(494, 0.22, 0.18, 0.2), 0.32)
        hum = int(room * RATE)
        h = np.arange(hum) / RATE
        out[:hum] += (0.06 * np.sin(2 * np.pi * 60 * h)).astype(np.float32)
    elif name == "error":
        put(thump(70, 0.12, 0.55), 0.0)
        put(thump(70, 0.12, 0.45), 0.18)
        put(tone(1400, 0.16, 0.12, 0.06), 0.36)
    return out


def main() -> None:
    timeline = json.loads((HERE / "timeline.json").read_text())
    voice, _ = sf.read(HERE / "build" / "voice.wav", dtype="float32")
    mix = voice.copy()
    for slot in timeline["slots"]:
        sound = build_sound(slot["sound"], slot["room"])
        i = int(slot["start"] * RATE)
        j = min(len(mix), i + len(sound))
        mix[i:j] += sound[: j - i]
    peak = float(np.max(np.abs(mix)))
    if peak > 0.98:
        mix *= 0.98 / peak
    sf.write(HERE / "build" / "mix.wav", mix, RATE)
    subprocess.run([
        "ffmpeg", "-hide_banner", "-loglevel", "error", "-y",
        "-i", str(HERE / "build" / "mix.wav"),
        "-ar", "48000", "-c:a", "aac", "-b:a", "160k", "-movflags", "+faststart",
        str(DOCS / "film.m4a"),
    ], check=True)
    print(f"film.m4a: {len(mix) / RATE:.1f}s, peak {peak:.2f}, {len(timeline['slots'])} sounds")


if __name__ == "__main__":
    main()
