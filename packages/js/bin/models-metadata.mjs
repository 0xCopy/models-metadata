#!/usr/bin/env node
// models-metadata <listing> [--workflow ID] [--inputs JSON] [--server NAME=URL]...
// Prints one JSON line per model and workflow: status, layers, live outputs and the merged profile.
import { resolveListing } from '../src/index.mjs';

const args = process.argv.slice(2);
const options = { servers: {} };
let listing;
for (let i = 0; i < args.length; i++) {
  const arg = args[i];
  if (arg === '--workflow') options.workflow = args[++i];
  else if (arg === '--inputs') options.inputs = JSON.parse(args[++i]);
  else if (arg === '--server') {
    const [name, ...url] = args[++i].split('=');
    options.servers[name] = url.join('=');
  } else if (arg === '-h' || arg === '--help') {
    console.log('usage: models-metadata <listing file or URL> [--workflow ID] [--inputs JSON] [--server NAME=URL]');
    process.exit(0);
  } else listing = arg;
}
if (!listing) {
  console.error('models-metadata: a listing file or URL is required');
  process.exit(2);
}
let failed = false;
for (const result of await resolveListing(listing, options)) {
  failed ||= result.status !== 'completed';
  console.log(JSON.stringify(result));
}
process.exit(failed ? 1 : 0);
