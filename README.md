# models-metadata

Two readers are the audience: the author of a model client who does not want to hard-code what every provider serves, and the model provider who wants the widest client adoption and can lend the advice and assistance its own roadblocks have already taught it.

Model metadata is what a client needs to know about a model route before it sends a request: how much context it accepts, how much output it can return, which request controls it honors, what a request costs, and how many can run at once. Vendors disagree on where those facts live and every client hard-codes them again, so this project is one schema for them, a `describedby` descriptor that carries a facts document in the `/models` listing a client already calls, and Arazzo 1.1 workflows that read what a host's own OpenAPI serves and fall back to a static facts document for the rest.

The OpenAI-compatible `GET /v1/models` endpoint tells clients which models exist. Most of the 48 model-list APIs and runners we read already publish a context size in a listing, a model-info call or a registry file: 38 of them, under 15 different spellings ([survey](survey/hosts.md), read 2026-12-11). For 20 of those 38 the reference page we read does not say what the number counts. The other 18 say prompt plus output, prompt only, the window being served, the trained maximum, or the model's maximum.

The spec is an optional layer for what a flat field cannot carry: the context a route actually serves, which temperature settings it accepts, what requests cost, and how many can run in parallel. A host that already publishes a plain field keeps it: the descriptor is added beside the host's own members and never replaces them ([contract](integrations/CONTRACT.md)).

![Before: GET /v1/models finds a model but leaves usage questions unanswered. With the spec: the same listing tells clients how much context fits, whether temperature is accepted, what tokens cost, and how many requests can run at once.](docs/listing.gif)

Status: version 0, a proposal. Three routes run end to end as workflows (`arazzo/ollama`, `arazzo/openai`, `arazzo/claude-sonnet-5.5`). The rest is inventory: 73 integrations that publish or check a static facts document, and coverage mappings for 14 client and registry configurations - the variations sampled so a consumer can understand the models it meets ([spec/coverage.md](spec/coverage.md)). The facts schema is therefore wider than any workflow fills today - limits, controls, caching, prices and concurrency are the runnable core, and the rest stays until a provider serves it.

OpenAPI describes the route and Arazzo the workflow over it. `openapi/facts-host.v0.json` is the one central description, of reading a facts document; a workflow names a vendor's own OpenAPI only where that vendor's API diverges. The project is not a registry and holds no model data: the schema defines the shape, and each host publishes its own route's facts. The facts document may travel inline as base64 or by url (size and digest are checked either way), and may be trimmed to the members a client needs. The goal is convergence, not authority: the providers' own pages and APIs are the source, and the schema changes when a vendor disagrees.

- Survey: [what 48 model-list APIs publish about context size](survey/hosts.md) and [how 18 repositories read it](survey/readers.md)
- Specification: [spec/profile.md](spec/profile.md)
- Cost model: [spec/cost-model.md](spec/cost-model.md)
- Schemas: [facts](schemas/facts.v0.json), [benchmarks](schemas/benchmarks.v0.json), [listing extension](schemas/listing.v0.json)
- Workflows: [examples in the spec](spec/profile.md#examples)
- Benchmarks: [needle-in-a-haystack curve and RULER results](examples/benchmarks/)
- Wire examples: [model listing](examples/listing.json), [route facts](examples/facts/openai.gpt-6.1-sol.api.json)
- Integration contract: [integrations/CONTRACT.md](integrations/CONTRACT.md)

## Checks

    python -m pip install jsonschema pytest
    python -m pytest tests
    node scripts/benchmark-plot.mjs --check

The first two commands install what the tests need and run them; the third checks that the benchmark chart matches its data. The tests check the documents: every schema is valid JSON Schema 2020-12, every example validates against its schema, every Arazzo workflow validates against Arazzo 1.1, and every descriptor in `examples/listing.json` matches the bytes it names. The workflows are checked too: each step names an operation that exists in its source description, each output names a path that exists in the facts schema, and `examples/effective/` must be what merging the layers produces. The kit is checked the same way: the mock host follows the host rules of the contract, and the probe tells its failure modes apart.

Two scripts maintain generated files. `scripts/describe.py` rewrites the descriptors in `examples/listing.json` after a document changes. `scripts/resolve.py` resolves every workflow without network into `examples/effective/`, the input a client adapter reads first, with live-only outputs listed separately (`--check` fails when the result is stale); `spec/recipe.md` is the recipe for writing such an adapter.

## Packages

The generators are the Arazzo runners themselves. Two thin packages pin one each and do the rest: follow a listing's `describedby` token, check the document's sha256 and size, run the workflow, and merge the layers it returns (least specific first). Neither holds provider or model data.

| Package | Runner | Use |
| --- | --- | --- |
| [`packages/python`](packages/python) (`models-metadata` on PyPI) | Jentic `arazzo-runner` 0.9.6 | `models-metadata <listing>` or `models_metadata.resolve_listing()` |
| [`packages/js`](packages/js/package.json) (`models-metadata` on npm) | `@usearazzo/runner` 1.0.1-alpha.38 | `npx models-metadata <listing>` or `resolveListing()` |

Both run every workflow in `arazzo/` over a loopback copy of this repo and must return exactly the layers in `examples/effective/`. `arazzo-runner` 0.9.6 finds operations by bare `operationId` only; the Python package rewrites `$sourceDescriptions.<name>.<operationId>` to the bare id when exactly one source declares it, and refuses otherwise.

## Automation

- `.github/workflows/generate.yml`: on a change to the spec, schemas, workflows or facts, regenerate the descriptor digests and `examples/effective/`, commit them on `main` (a pull request fails instead when they are stale), and test both packages.
- `.github/workflows/release.yml`: a tag `vX.Y.Z` checks that every derived file matches the tagged spec, builds both packages at `X.Y.Z`, attaches them to the GitHub release, and publishes to PyPI and npm when the repository variables `PUBLISH_PYPI` / `PUBLISH_NPM` are `true` (PyPI trusted publishing; npm `NPM_TOKEN` secret).

## Contributing

Version 0 is a proposal and review is the work right now. Facts in the examples were read from the cited pages on 2026-12-02. Two readers are wanted most: the author of a client who does not want to hard-code, and the provider who wants maximum client adoption. Spec writers and researchers are welcome too - bring a case this spec gets wrong, a client's or provider's customization, a facts document for a route you serve, or the roadblocks you hit implementing one and the advice you would give the next team.

- Email: northrup.james@gmail.com
- GitHub: [jnorthrup](https://github.com/jnorthrup) on [0xcopy/models-metadata](https://github.com/0xcopy/models-metadata) - issues and pull requests welcome.

## License

MIT. See [LICENSE](LICENSE).
