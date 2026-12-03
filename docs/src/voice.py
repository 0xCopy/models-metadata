"""Perform docs/src/script.json with Kokoro and write the voice track and its timeline.

    python docs/src/voice.py            # needs mlx-audio, misaki[en], soundfile (Apple silicon)

Each sentence is one clip, cached outside git by a hash of model, voice, speed and text, so a
reworded sentence costs only itself. The clips are laid on one timeline with the gaps the script
names; a gap that carries a sound is left silent here and listed in the timeline as a slot.

Writes:
  docs/src/build/voice.wav      the voice alone, 24 kHz mono (not committed)
  docs/src/timeline.json        every sentence's start and end, every sound slot, the duration
"""
from __future__ import annotations

import hashlib
import json
import os
from pathlib import Path

import numpy as np
import soundfile as sf

HERE = Path(__file__).resolve().parent
CACHE = Path(os.environ.get("MM_VOICE_CACHE", Path.home() / ".cache" / "models-metadata-voice"))
RATE = 24000


def clip(model, voice: dict, text: str) -> np.ndarray:
    key = hashlib.sha256(json.dumps([voice, text], sort_keys=True).encode()).hexdigest()[:24]
    path = CACHE / f"{key}.wav"
    if path.exists():
        return sf.read(path, dtype="float32")[0]
    parts = [np.array(r.audio, dtype=np.float32).reshape(-1)
             for r in model().generate(text=text, voice=voice["voice"], speed=voice["speed"], lang_code=voice["lang"])]
    audio = trim(np.concatenate(parts))
    CACHE.mkdir(parents=True, exist_ok=True)
    sf.write(path, audio, RATE)
    return audio


def trim(audio: np.ndarray, floor: float = 0.004, keep: float = 0.03) -> np.ndarray:
    """Cut leading and trailing silence, so the gaps on the timeline are the script's, not the model's."""
    loud = np.flatnonzero(np.abs(audio) > floor)
    if not len(loud):
        return audio
    pad = int(keep * RATE)
    return audio[max(0, loud[0] - pad): min(len(audio), loud[-1] + pad)]


def main() -> None:
    script = json.loads((HERE / "script.json").read_text())
    voice, gaps = script["voice"], script["gaps"]
    loaded = []

    def model():
        if not loaded:
            from mlx_audio.tts.utils import load_model
            loaded.append(load_model(voice["model"]))
        return loaded[0]

    track = [np.zeros(int(gaps["lead_in"] * RATE), dtype=np.float32)]
    at = gaps["lead_in"]
    scenes, slots, words = [], [], 0
    for s, scene in enumerate(script["scenes"]):
        start = 0.0 if s == 0 else at - gaps["scene"] / 2   # a scene changes in the middle of the pause before it
        sentences = []
        for i, sentence in enumerate(scene["sentences"]):
            audio = clip(model, voice, sentence.get("speak", sentence["say"]))
            words += len(sentence["say"].split())
            sentences.append({"i": i, "say": sentence["say"], "start": round(at, 3), "end": round(at + len(audio) / RATE, 3)})
            track.append(audio)
            at += len(audio) / RATE
            last = i == len(scene["sentences"]) - 1
            after = sentence.get("after")
            gap = after["gap"] if after else 0.0
            if after:
                slots.append({"sound": after["sound"], "scene": scene["id"], "after": i,
                              "start": round(at + 0.08, 3), "room": round(gap - 0.16, 3)})
            gap += (gaps["lead_out"] if s == len(script["scenes"]) - 1 else gaps["scene"]) if last else (0 if after else gaps["sentence"])
            track.append(np.zeros(int(round(gap * RATE)), dtype=np.float32))
            at += int(round(gap * RATE)) / RATE
        scenes.append({"id": scene["id"], "title": scene["title"], "start": round(start, 3), "sentences": sentences})
    for scene, following in zip(scenes, scenes[1:] + [None]):
        scene["end"] = following["start"] if following else round(at, 3)
    audio = np.concatenate(track)
    build = HERE / "build"
    build.mkdir(exist_ok=True)
    sf.write(build / "voice.wav", audio, RATE)
    timeline = {"title": script["title"], "subtitle": script["subtitle"], "voice": voice, "rate": RATE,
                "duration": round(len(audio) / RATE, 3), "words": words, "sounds": script["sounds"],
                "slots": slots, "scenes": scenes}
    (HERE / "timeline.json").write_text(json.dumps(timeline, indent=1, ensure_ascii=False) + "\n")
    print(f"{timeline['duration']} s, {words} words, {sum(len(s['sentences']) for s in scenes)} sentences, {len(slots)} sound slots")
    for scene in scenes:
        print(f"  {scene['start']:7.2f} {scene['end']:7.2f}  {scene['id']}")


if __name__ == "__main__":
    main()
