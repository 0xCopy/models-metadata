# Art contract for the film

One SVG per scene, `docs/art/<scene id>.svg`, drawn by hand as code. The page (`docs/film.js`)
owns the clock: it shows, hides and moves elements from the attributes below. An SVG holds no
animation of its own.

## The frame

- Root: `<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 1920 1080">`, with its own
  full-frame background.
- Reserved for the page, keep clear of anything that matters: the top band `y < 110` (scene
  title, drawn by the page at the left) and the bottom band `y > 880` (captions).
- Self-contained: no `<script>`, `<image>`, `<foreignObject>`, SMIL, CSS animation or
  transition, `@import`, or external `href`. Gradients, filters, `<defs>`/`<use>` with `#`
  references and a `<style>` block of static rules are fine.
- Text is `<text>`, in a system font stack (`ui-monospace, SFMono-Regular, Menlo, monospace`
  for code and data; `-apple-system, "Segoe UI", Helvetica, Arial, sans-serif` for labels).
  The smallest text is 26 px in viewBox units: the film is also watched on a phone.

## Cues

Sentences of a scene are numbered from 0, in the order of `docs/src/script.json`.

| Attribute | Meaning |
| --- | --- |
| none | visible for the whole scene |
| `data-cue="k"` | enters when sentence k starts |
| `data-until="k"` | leaves when sentence k starts |
| `data-fx` | how it enters: `fade` (default), `rise` (from 40 px below), `pop` (scale from 0.8 about its own centre), `draw` (a stroked path draws along its length), `slide-left`, `slide-right` (from 120 px off that side) |
| `data-sound="id"` | belongs to a sound of this scene: it enters when the sound starts |
| `data-sound="id" data-n="j"` | enters on hit j of a sound that has several hits (`fields3`: 3, `stamps14`: 14, `dtmf`: 11, `wheelgun`: 2, `typing`: use `data-n` 0..N-1 for N typed chunks) |
| `data-sound="id" data-fx="pass"` | crosses the frame from off the left edge to off the right edge during the sound (`flyby`) |

An entry takes about half a second. Put a cue on a group (`<g data-cue="2">`) rather than on
every child. Do not put a `transform` attribute on an element that carries `data-cue`,
`data-sound` or `data-fx`: the page writes that element's transform. Wrap it in a `<g>` that
holds the position instead.

`python docs/src/check_art.py` checks all of this.
