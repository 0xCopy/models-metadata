// Runs the repository's own workflows through @usearazzo/runner over a loopback copy of the repo,
// and checks the merged layers against examples/effective/, which scripts/resolve.py writes.
import { test, before, after } from 'node:test';
import assert from 'node:assert/strict';
import { createServer } from 'node:http';
import { createHash } from 'node:crypto';
import { readFile, writeFile, mkdtemp } from 'node:fs/promises';
import { tmpdir } from 'node:os';
import { join, resolve, normalize } from 'node:path';
import { fileURLToPath } from 'node:url';
import { resolveListing, runProfile, merge, outputsToLayers, profileDescriptors } from '../src/index.mjs';

const ROOT = resolve(fileURLToPath(new URL('../../..', import.meta.url)));
let server;
let base;
const served = [];

before(async () => {
  server = createServer(async (req, res) => {
    const path = normalize(join(ROOT, decodeURIComponent(new URL(req.url, 'http://x').pathname)));
    served.push(new URL(req.url, 'http://x').pathname);
    if (!path.startsWith(ROOT)) return res.writeHead(403).end();
    try {
      res.writeHead(200, { 'content-type': 'application/json' }).end(await readFile(path));
    } catch {
      res.writeHead(404).end();
    }
  });
  await new Promise((ok) => server.listen(0, '127.0.0.1', ok));
  base = `http://127.0.0.1:${server.address().port}`;
});
after(() => server.close());

const expected = async (name) => JSON.parse(await readFile(join(ROOT, 'examples/effective', `${name}.json`), 'utf8'));
const servers = () => ({ facts: `${base}/examples` });

const routes = [['claude-sonnet-5.5', 'anthropic'], ['claude-sonnet-5.5', 'openrouter'], ['claude-sonnet-5.5', 'nous'],
  ['openai', 'codex_on_chatgpt_plan']];
for (const [profile, workflow] of routes) {
  test(`${profile} ${workflow}: the runner's layers match the static resolution`, async () => {
    served.length = 0;
    const result = await runProfile(`${base}/arazzo/${profile}/arazzo.json`, workflow, { servers: servers() });
    const want = await expected(`${profile}.${workflow}`);
    assert.ok(served.some((path) => path.startsWith('/examples/facts/')), `facts came from the loopback copy: ${served}`);
    assert.equal(result.status, 'completed');
    assert.deepEqual(result.layers, want.layers);
    assert.deepEqual(result.effective, want.effective);
  });
}

async function listingFor(digestOverride) {
  const path = 'arazzo/claude-sonnet-5.5/arazzo.json';
  const bytes = await readFile(join(ROOT, path));
  const digest = digestOverride ?? `sha256:${createHash('sha256').update(bytes).digest('hex')}`;
  const listing = { object: 'list', data: [{ id: 'claude-sonnet-5.5', object: 'model', owned_by: 'anthropic',
    describedby: [{ mediaType: 'application/vnd.oai.workflows+json;version=1.1.0', digest, size: bytes.length, urls: [`${base}/${path}`] }] }] };
  const file = join(await mkdtemp(join(tmpdir(), 'mm-')), 'listing.json');
  await writeFile(file, JSON.stringify(listing));
  return file;
}

test('a listing token leads to the profile, and every workflow runs', async () => {
  const results = await resolveListing(await listingFor(), { servers: servers() });
  assert.deepEqual(results.map((r) => [r.model, r.workflow, r.status]),
    [['claude-sonnet-5.5', 'anthropic', 'completed'], ['claude-sonnet-5.5', 'openrouter', 'completed'], ['claude-sonnet-5.5', 'nous', 'completed']]);
});

test('a wrong digest is refused before anything runs', async () => {
  await assert.rejects(resolveListing(await listingFor(`sha256:${'0'.repeat(64)}`), { servers: servers() }), /digest mismatch/);
});

test('descriptors of other media types are ignored', () => {
  const listing = { data: [{ id: 'm', describedby: [{ mediaType: 'application/json', urls: ['x'] }] }, { id: 'n' }] };
  assert.deepEqual(profileDescriptors(listing), []);
});

test('dotted outputs set one value in a layer; missing ones are live', () => {
  const { layers, live } = outputsToLayers({ provider: { limit: { context: 1 } }, 'account.limit.context': 5 },
    ['provider', 'account.limit.context', 'provider.deployment.vram_bytes']);
  assert.deepEqual(layers, { provider: { limit: { context: 1 } }, account: { limit: { context: 5 } } });
  assert.deepEqual(live, ['provider.deployment.vram_bytes']);
});

test('merge is jq *: objects merge, the rest replaces, null replaces', () => {
  assert.deepEqual(merge({ a: { b: 1, c: [1] }, d: 1 }, { a: { c: [2] }, d: null }), { a: { b: 1, c: [2] }, d: null });
});
