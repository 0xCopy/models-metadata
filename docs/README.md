https://0xcopy.github.io/models-metadata/


# docs/: the introduction film

A three minute narrated film about models-metadata: SVG scenes drawn in the
browser, captioned from the voice timeline, with a Kokoro voice track.

Open `index.html` (served over HTTP, not `file://`) for the live film. It
autoplays silent when scrolled into view; the play button starts the sound.
`index.html?render=1` exposes `window.film = {duration, renderAt}` for the
offline capture.

## Pipeline

    python docs/src/voice.py     # script.json -> build/voice.wav + timeline.json (Kokoro, af_heart)
    python docs/src/foley.py     # timeline slots -> sound effects mixed under the voice -> film.m4a
    python docs/src/check_art.py # art/*.svg against the cue contract (ART.md)
    python docs/src/render.py --srt   # headless Chrome frames -> SRT captions + WebM (VP9/Opus) for the web page

The voice cache lives outside git (`~/.cache/models-metadata-voice`), keyed by
a hash of model, voice, speed and text, so a reworded sentence costs only itself.

## Pieces

- `src/script.json` - the words, scene by scene, with `say` (caption) and
  `speak` (voice, when they differ) and the sound slots.
- `src/timeline.json` - every sentence's exact start and end, every sound slot,
  the total duration. Generated; do not hand-edit.
- `art/<scene>.svg` - one hand-coded SVG per scene; holds no animation of its
  own. `src/ART.md` is the cue contract (`data-cue`, `data-until`, `data-sound`,
  `data-fx`).
- `film.js` - the clock. Every frame is a function of the film time in seconds,
  so seeking, playback and the offline render agree.
- `film.m4a` - the mixed voice and foley track (AAC 48 kHz, faststart).
