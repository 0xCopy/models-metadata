"""Synthesize the film's foley into the voice track, then write docs/film.m4a.

    python docs/src/foley.py

The timeline names each sound slot by start and room (docs/src/timeline.json).
Every sound is generated here as code - no samples, no downloads, no gunshots:
short sine partials with fast decays (UI ticks and chimes), filtered noise for
air, and a soft low sine for weight. Mixed under the Kokoro voice at 24 kHz and
encoded once to AAC 48 kHz with faststart. Deterministic: the same timeline
gives the same mix.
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
    """An exponential decay with a short attack - the envelope of everything here."""
    t = np.arange(n) / RATE
    a = np.clip(t / attack, 0, 1)
    return a * np.exp(-t / decay)


def noise(n: int, decay: float = 0.02) -> np.ndarray:
    """Filtered noise: a one-pole low-pass keeps it soft rather than hissy."""
    raw = rng.standard_normal(n)
    out = np.empty(n)
    prev = 0.0
    for i, x in enumerate(raw):          # deterministic and short; n is milliseconds
        prev = prev + (x - prev) * 0.25
        out[i] = prev
    return out * env(n, 0.001, decay)


def tick(dur: float = 0.010, amp: float = 0.35, f: float = 3200) -> np.ndarray:
    """A UI tick: one very short high sine plus a sliver of noise."""
    n = int(dur * RATE)
    t = np.arange(n) / RATE
    return amp * env(n, 0.001, 0.004) * (np.sin(2 * np.pi * f * t) + 0.2 * noise(n, 0.003))


def tone(freq: float, dur: float, amp: float = 0.2, decay: float = 0.10) -> np.ndarray:
    """A soft bell: the fundamental plus a quiet octave, both decaying."""
    n = int(dur * RATE)
    t = np.arange(n) / RATE
    e = env(n, 0.004, decay)
    return amp * e * (np.sin(2 * np.pi * freq * t) + 0.25 * np.sin(2 * np.pi * 2 * freq * t))


def chirp(f0: float, f1: float, dur: float, amp: float = 0.2) -> np.ndarray:
    """A short glide from f0 to f1 - the 'data is moving' sound."""
    n = int(dur * RATE)
    t = np.arange(n) / RATE
    freq = f0 + (f1 - f0) * (t / dur)
    return amp * env(n, 0.004, dur / 2.5) * np.sin(2 * np.pi * np.cumsum(freq) / RATE)


def low(freq: float = 70.0, dur: float = 0.12, amp: float = 0.35) -> np.ndarray:
    """A soft low sine with a slow swell - weight, not a drum."""
    n = int(dur * RATE)
    t = np.arange(n) / RATE
    return amp * env(n, 0.01, 0.06) * np.sin(2 * np.pi * freq * t)


def build_sound(name: str, room: float) -> np.ndarray:
    n = int(room * RATE)
    out = np.zeros(n, dtype=np.float32)

    def put(sig: np.ndarray, at: float) -> None:
        i = int(at * RATE)
        j = min(n, i + len(sig))
        if i < n:
            out[i:j] += sig[: j - i]

    if name == "send":
        put(tick(0.010, 0.4, 2600), 0.0)
        put(chirp(520, 990, 0.11, 0.16), 0.03)
    elif name == "fields3":
        for k in range(3):
            put(tick(0.009, 0.3, 3000 + 300 * k), k * (room / 3))
    elif name == "stamps14":
        for k in range(14):
            put(low(60 + 4 * (k % 3), 0.08, 0.22), k * (room / 14))
            put(tick(0.007, 0.18, 2400), k * (room / 14) + 0.005)
    elif name == "reject":
        put(tone(220, 0.16, 0.16, 0.12), 0.0)
        put(tone(196, 0.20, 0.16, 0.12), 0.19)
    elif name == "typing":
        for k in range(16):
            at = 0.02 + k * (room * 0.72 / 16) + rng.uniform(0, 0.01)
            put(tick(0.007, rng.uniform(0.15, 0.3), rng.uniform(2200, 3400)), at)
        put(low(90, 0.1, 0.3), room * 0.8)
    elif name == "latch":
        put(tick(0.008, 0.4, 1800), 0.0)
        put(tick(0.008, 0.35, 1500), 0.018)
        put(tone(1200, 0.16, 0.10, 0.05), 0.02)
    elif name == "mismatch":
        put(tone(330, 0.24, 0.16, 0.22), 0.0)
        put(tone(466, 0.30, 0.16, 0.24), 0.34)
        hum = min(n, int(0.9 * RATE))
        h = np.arange(hum) / RATE
        out[:hum] += (0.04 * np.sin(2 * np.pi * 110 * h) * np.exp(-h / 0.5)).astype(np.float32)
    elif name == "error":
        put(low(64, 0.14, 0.45), 0.0)
        put(low(64, 0.14, 0.35), 0.2)
        put(tone(660, 0.18, 0.10, 0.08), 0.4)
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
