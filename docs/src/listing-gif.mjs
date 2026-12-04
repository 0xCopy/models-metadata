// From the repo root: node docs/src/listing-gif.mjs [output.gif]
// Requires rsvg-convert and ImageMagick 7. Set LISTING_FRAMES to keep PNGs for review.
import { execFileSync } from 'node:child_process';
import { mkdtempSync, mkdirSync, rmSync } from 'node:fs';
import { tmpdir } from 'node:os';
import { join } from 'node:path';
import { fileURLToPath } from 'node:url';

const out = process.argv[2] ?? fileURLToPath(new URL('../listing.gif', import.meta.url));
const dir = process.env.LISTING_FRAMES ?? mkdtempSync(join(tmpdir(), 'listing-gif-'));
mkdirSync(dir, { recursive: true });
const W = 960, H = 524;
const ink = '#f4f7fd', muted = '#abbcd5', teal = '#6be8cf', amber = '#ffd394';
const bg = '#0e1828', panel = '#16263c';
const esc = s => String(s).replaceAll('&', '&amp;').replaceAll('<', '&lt;').replaceAll('>', '&gt;');
const box = (x, y, w, h, fill, stroke = 'none', r = 12) =>
  `<rect x="${x}" y="${y}" width="${w}" height="${h}" rx="${r}" fill="${fill}" stroke="${stroke}"/>`;
const txt = (x, y, s, size, fill = ink, weight = 400, mono = false) =>
  `<text x="${x}" y="${y}" font-family="${mono ? 'Menlo, monospace' : 'Verdana, sans-serif'}" font-size="${size}" font-weight="${weight}" fill="${fill}">${esc(s)}</text>`;

const cards = [
  ['01', 'CONTEXT SIZE', 'How much fits?', '8,192 tokens', 'Budget prompt + reply'],
  ['02', 'TEMPERATURE', 'Can I set it?', '0.0–1.0 accepted', 'Choose a supported setting'],
  ['03', 'TOKEN COST', 'What will it cost?', '$1 input / $3 output', 'Per 1M tokens · estimate spend'],
  ['04', 'CONCURRENCY', 'How many at once?', '4 parallel requests', 'Queue the rest'],
];

const scenes = [
  ['01  /  BEFORE', 'A model ID is not a usage guide.',
    'You found atlas-4. Can your client tell how this host serves it?'],
  ['02  /  WITH THE SPEC', 'Same listing. Now you know the limits.',
    'Standard facts per model and host. Illustrative values for atlas-4:'],
  ['03  /  WHY IT MATTERS', 'Hosts and clients speak the same format.',
    'Same endpoint. No provider-specific field guessing.'],
];

function scene(n) {
  const [step, headline, subhead] = scenes[n];
  const accent = n ? teal : amber;
  let svg = box(0, 0, W, H, bg, 'none', 0);
  svg += '<rect width="960" height="524" fill="url(#grid)"/>';
  svg += box(32, 24, 896, 55, '#0a1321', '#314560');
  svg += box(46, 35, 200, 33, '#17394a', 'none', 8);
  svg += txt(60, 58, 'GET /v1/models', 19, teal, 700, true);
  svg += txt(264, 57, 'OPENAI-COMPATIBLE', 15, muted, 700);
  svg += txt(668, 57, 'ID: atlas-4', 17, ink, 400, true);
  svg += txt(32, 113, step, 15, accent, 700, true);
  svg += txt(32, 157, headline, 35, ink, 700);
  svg += txt(32, 190, subhead, 20, muted);
  for (const [i, [num, label, question, value, use]] of cards.entries()) {
    const x = 32 + (i % 2) * 456, y = 211 + Math.floor(i / 2) * 108;
    svg += box(x, y, 440, 96, panel, n ? '#2c655f' : '#3c4c63');
    svg += txt(x + 16, y + 25, num, 15, accent, 700, true);
    svg += txt(x + 50, y + 25, label, 15, muted, 700);
    svg += txt(x + 50, y + 54, n ? value : question, 25, n ? teal : ink, 700);
    if (n) svg += txt(x + 50, y + 79, use, 16, ink);
    else svg += txt(x + 50, y + 79, 'No portable answer', 16, muted);
  }
  svg += box(32, 429, 896, 63, n === 2 ? '#144039' : '#101e30', n === 2 ? '#4fa68c' : '#314560');
  if (n === 2) {
    svg += txt(50, 454, 'HOST publishes', 17, teal, 700);
    svg += txt(232, 454, '→', 20, teal);
    svg += txt(269, 454, 'GET /v1/models', 17, ink, 700, true);
    svg += txt(452, 454, '→', 20, teal);
    svg += txt(491, 454, 'CLIENT reads', 17, teal, 700);
    svg += txt(50, 478, 'One spec, with code generators for hosts and clients.', 17, ink);
  } else {
    svg += txt(50, 469, n ? 'The listing tells the client how to use the model it found.' :
      'Providers use different fields or leave the answers out.', 20, ink);
  }
  for (let i = 0; i < scenes.length; i++) {
    svg += box(32 + 52 * i, 507, 44, 4, i === n ? accent : '#384d67', 'none', 2);
  }
  return svg;
}

const art = scenes.map((_, i) => scene(i));
const frames = [];
function frame(name, body, delay, clip = '') {
  const path = join(dir, `${name}.png`);
  const svg = `<svg xmlns="http://www.w3.org/2000/svg" width="${W}" height="${H}">
    <defs><pattern id="grid" width="24" height="24" patternUnits="userSpaceOnUse">
    <circle cx="1" cy="1" r="1" fill="#263954"/></pattern>${clip}</defs>${body}</svg>`;
  execFileSync('rsvg-convert', ['-o', path], { input: svg });
  frames.push('-delay', String(delay), path);
}

try {
  for (const [i, hold] of [285, 435, 530].entries()) {
    frame(`scene-${i + 1}`, art[i], hold);
    if (i === art.length - 1) break;
    for (let j = 1; j <= 4; j++) {
      // Only wipe the content; the endpoint stays fixed throughout.
      const edge = W * j / 5;
      frame(`wipe-${i + 1}-${j}`, `${art[i]}<g clip-path="url(#wipe)">${art[i + 1]}</g>` +
        box(edge, 91, 2, 423, teal, 'none', 0), 5,
      `<clipPath id="wipe"><rect x="0" y="91" width="${edge}" height="433"/></clipPath>`);
    }
  }
  execFileSync('magick', [...frames, '-loop', '0', '-layers', 'Optimize', out]);
} finally {
  if (!process.env.LISTING_FRAMES) rmSync(dir, { recursive: true, force: true });
}
