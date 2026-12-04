// node scripts/benchmark-plot.mjs [--check]
import assert from 'node:assert/strict';
import { readFileSync, writeFileSync } from 'node:fs';

const dir = new URL('../examples/benchmarks/', import.meta.url);
const read = name => readFileSync(new URL(name, dir), 'utf8');

function dataset(name, columns) {
  const [header, ...rows] = read(`${name}.tsv`).trimEnd().split('\n');
  assert.equal(header, columns.join('\t'));
  const data = rows.map(row => {
    const fields = row.split('\t');
    assert.equal(fields.length, columns.length);
    assert(fields.every(s => s !== '' && Number.isFinite(Number(s))));
    return fields.map(Number);
  });
  const keys = new Set(data.map(row => row.slice(0, -1).join('\t')));
  assert.equal(keys.size, data.length, 'duplicate benchmark coordinates');
  const observations = new Set(data.map(row => row.join('\t')));
  for (const point of JSON.parse(read(`${name}.json`)).results[0].points) {
    assert(observations.has(columns.map(c => point[c]).join('\t')), 'JSON excerpt differs from TSV');
  }
  return data;
}

const rows = dataset('niah.gpt-4-128k', ['context_tokens', 'depth_percent', 'score']);
dataset('ruler.llama-3.1-8b-instruct', ['context_tokens', 'accuracy']);
const lengths = [...new Set(rows.map(([tokens]) => tokens))].sort((a, b) => a - b);
const depths = new Set(rows.map(([, depth]) => depth));
assert(rows.every(([tokens, depth, score]) => tokens > 0 && depth >= 0 && depth <= 100 && score >= 1 && score <= 10));
assert.equal(rows.length, lengths.length * depths.size, 'incomplete context/depth grid');
const data = lengths.map(tokens => {
  const scores = rows.filter(row => row[0] === tokens).map(row => row[2]);
  return { tokens, min: Math.min(...scores), mean: scores.reduce((a, b) => a + b, 0) / scores.length };
});

const x = tokens => 53 + 577 * (tokens - lengths[0]) / (lengths.at(-1) - lengths[0]);
const y = score => 206 - 145 * (score - 1) / 9;
const line = (a, b, c, d, stroke) => `<path d="M${a} ${b}H${c}V${d}" stroke="${stroke}" fill="none"/>`;
const text = (x, y, label, anchor = 'start') => `<text x="${x}" y="${y}" text-anchor="${anchor}">${label}</text>`;
const curve = (key, color, dash = '') => `<polyline points="${data.map(p => `${x(p.tokens).toFixed(1)},${y(p[key]).toFixed(1)}`).join(' ')}" fill="none" stroke="${color}" stroke-width="3" stroke-linejoin="round" ${dash}/>`;
const svg = `<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 660 260" width="660" height="260" role="img" aria-labelledby="title description">
<title id="title">Needle in a haystack: GPT-4 128K</title>
<desc id="description">Mean retrieval score and worst observed depth by context length. The first dip is at 73,571 tokens. All depths recover at 91,714. At 128,000 tokens the mean is 7.1 out of 10 and the worst is 1.</desc>
<rect width="660" height="260" rx="8" fill="#f8fafc"/>
<g font-family="system-ui, sans-serif" font-size="14" fill="#1e293b">
${text(53, 29, 'Retrieval score (1–10)')}
<path d="M337 24h23" stroke="#115e59" stroke-width="3"/>${text(367, 29, 'Mean')}
<path d="M443 24h23" stroke="#a03d13" stroke-width="3" stroke-dasharray="6 4"/>${text(473, 29, 'Worst depth')}
${[1, 3, 5, 7, 10].map(s => line(53, y(s), 630, y(s), '#cbd5e1') + text(42, y(s) + 5, s, 'end')).join('\n')}
${[1000, 64500, 73571, 91714, 128000].map(tokens => {
    const xx = x(tokens).toFixed(1), label = (tokens / 1000).toFixed(1).replace(/\.0$/, '') + 'K';
    return line(xx, 206, xx, 212, '#64748b') + text(xx, 231, label, 'middle');
  }).join('\n')}
${curve('mean', '#115e59')}
${curve('min', '#a03d13', 'stroke-dasharray="6 4"')}
${text(342, 252, 'Context length (tokens)', 'middle')}
</g>
</svg>\n`;

if (process.argv.includes('--check')) assert.equal(read('niah.gpt-4-128k.svg'), svg);
else writeFileSync(new URL('niah.gpt-4-128k.svg', dir), svg);
