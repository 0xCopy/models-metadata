// models-metadata: follow a models listing's describedby token to its route profile, run the
// profile's Arazzo workflow with @usearazzo/runner, and merge the layers it returns.
// Holds no provider or model data: everything comes from the listing and the documents it names.
import { createHash } from 'node:crypto';
import { readFile } from 'node:fs/promises';
import { pathToFileURL } from 'node:url';
import { ArazzoRunner } from '@usearazzo/runner';

export const PROFILE_MEDIA_TYPE = 'application/vnd.oai.workflows+json';
export const LAYERS = ['model', 'provider', 'account'];

const toURL = (source) => (/^[a-z][a-z0-9+.-]*:/i.test(source) ? new URL(source) : pathToFileURL(source));

export async function readBytes(source) {
  const url = toURL(source);
  if (url.protocol === 'file:') return new Uint8Array(await readFile(url));
  const response = await fetch(url);
  if (!response.ok) throw new Error(`GET ${url} answered ${response.status}`);
  return new Uint8Array(await response.arrayBuffer());
}

export async function readJSON(source) {
  return JSON.parse(new TextDecoder().decode(await readBytes(source)));
}

/** The profile descriptors of a listing: one {model, descriptor} per model and Arazzo descriptor. */
export function profileDescriptors(listing) {
  const found = [];
  for (const item of listing?.data ?? []) {
    for (const descriptor of item?.describedby ?? []) {
      const media = String(descriptor?.mediaType ?? '').split(';')[0].trim();
      if (media === PROFILE_MEDIA_TYPE) found.push({ model: item.id, descriptor });
    }
  }
  return found;
}

/** Fetch a descriptor's document and check its size and sha256; a mismatch throws. */
export async function fetchVerified(descriptor) {
  const url = descriptor?.urls?.[0];
  if (!url) throw new Error('descriptor has no urls');
  const bytes = await readBytes(url);
  if (descriptor.size !== undefined && bytes.length !== descriptor.size) {
    throw new Error(`size mismatch for ${url}: descriptor ${descriptor.size}, fetched ${bytes.length}`);
  }
  const [algorithm, expected] = String(descriptor.digest ?? '').split(':');
  if (algorithm !== 'sha256' || !expected) throw new Error(`unsupported digest ${descriptor.digest}`);
  const actual = createHash('sha256').update(bytes).digest('hex');
  if (actual !== expected) throw new Error(`digest mismatch for ${url}: descriptor ${expected}, fetched ${actual}`);
  return { url, bytes, document: JSON.parse(new TextDecoder().decode(bytes)) };
}

const isObject = (v) => v !== null && typeof v === 'object' && !Array.isArray(v);

/** jq `*`: objects merge recursively; anything else on the right replaces. */
export function merge(left, right) {
  if (!isObject(left) || !isObject(right)) return structuredClone(right);
  const out = structuredClone(left);
  for (const [key, value] of Object.entries(right)) out[key] = key in out ? merge(out[key], value) : structuredClone(value);
  return out;
}

/** Turn a workflow's outputs into layers: `provider` is a whole layer, `provider.limit.context` one value in it. */
export function outputsToLayers(outputs, declared = Object.keys(outputs ?? {})) {
  const layers = {};
  const live = [];
  for (const name of declared) {
    const [layer, ...path] = name.split('.');
    if (!LAYERS.includes(layer)) continue;
    if (!(name in (outputs ?? {})) || outputs[name] === undefined) {
      live.push(name);
      continue;
    }
    if (path.length === 0) {
      layers[layer] = merge(layers[layer] ?? {}, outputs[name]);
      continue;
    }
    let node = (layers[layer] ??= {});
    for (const key of path.slice(0, -1)) node = isObject(node[key]) ? node[key] : (node[key] = {});
    node[path.at(-1)] = outputs[name];
  }
  return { layers, live };
}

export function effective(layers) {
  return LAYERS.filter((name) => name in layers).reduce((acc, name) => merge(acc, layers[name]), {});
}

/**
 * Run one workflow of a profile. `servers` maps a source description name to a server URL that
 * replaces the one its OpenAPI declares (a mirror, or a loopback copy in tests).
 */
export async function runProfile(arazzo, workflowId, { inputs = {}, servers = {} } = {}) {
  const runner = await ArazzoRunner.load(toURL(arazzo).href);
  const executeOptions = Object.fromEntries(Object.entries(servers).map(([name, server]) => [name, { server }]));
  const result = await runner.execute(workflowId, { inputs, executeOptions });
  const document = await readJSON(arazzo);
  const workflow = document.workflows.find((w) => w.workflowId === workflowId);
  const { layers, live } = outputsToLayers(result.outputs ?? {}, Object.keys(workflow?.outputs ?? {}));
  const steps = (result.steps ?? []).map((s) => ({ stepId: s.stepId, successful: Boolean(s.successful) }));
  const status = result.status === 'completed' && steps.every((s) => s.successful) ? 'completed' : 'failed';
  return { workflow: workflowId, status, steps, layers, live, effective: effective(layers) };
}

/** Every profile a listing points at: verify each descriptor, then run each of its workflows (or one). */
export async function resolveListing(source, { workflow, inputs = {}, servers = {} } = {}) {
  const listing = await readJSON(source);
  const results = [];
  for (const { model, descriptor } of profileDescriptors(listing)) {
    const { url, document } = await fetchVerified(descriptor);
    const ids = workflow ? [workflow] : document.workflows.map((w) => w.workflowId);
    for (const id of ids) {
      results.push({ model, profile: url, digest: descriptor.digest, ...(await runProfile(url, id, { inputs, servers })) });
    }
  }
  return results;
}
