# models-metadata

The OpenAI-compatible `GET /v1/models` endpoint tells clients which models exist. Most of the 48 model-list APIs and runners we read already publish a context size in a listing, a model-info call or a registry file: 38 of them, under 15 different spellings ([survey](survey/hosts.md), read 2026-12-11). For 20 of those 38 the reference page we read does not say what the number counts. The other 18 say prompt plus output, prompt only, the window being served, the trained maximum, or the model's maximum.

This spec is an optional layer for what a flat field cannot carry: the context a route actually serves, which temperature settings it accepts, what requests cost, and how many can run in parallel. A host that already publishes a plain field keeps it: the descriptor is added beside the host's own members and never replaces them ([contract](integrations/CONTRACT.md)).

![Before: GET /v1/models finds a model but leaves usage questions unanswered. With the spec: the same listing tells clients how much context fits, whether temperature is accepted, what tokens cost, and how many requests can run at once.](docs/listing.gif)

Hosts and clients get one shared format and code generators for both sides, so clients can budget tokens, choose supported settings, estimate cost, and schedule requests without guessing at provider-specific fields. See the [host and client contract](integrations/CONTRACT.md) and the [Arazzo 1.1](https://spec.openapis.org/arazzo/v1.1.0.html) workflows over the OpenAPI descriptions providers already publish.

- Survey: [what 48 model-list APIs publish about context size](survey/hosts.md) and [how 18 repositories read it](survey/readers.md)
- Specification: [spec/profile.md](spec/profile.md)
- Cost model: [spec/cost-model.md](spec/cost-model.md)
- Schemas: [facts](schemas/facts.v0.json), [benchmarks](schemas/benchmarks.v0.json), [listing extension](schemas/listing.v0.json)
- Workflows: [examples in the spec](spec/profile.md#examples)
- Benchmarks: [needle-in-a-haystack curve and RULER results](examples/benchmarks/)
- Wire examples: [model listing](examples/listing.json), [route facts](examples/facts/openai.gpt-6.1-sol.api.json)

Status: version 0, not deployed by any provider. Facts in the examples were read from the cited pages on 2026-12-02.

## Checks

    python -m pip install jsonschema pytest
    python -m pytest tests
    node scripts/benchmark-plot.mjs --check

The tests validate the schemas, every example, and every workflow against the published Arazzo 1.1 schema, and check that each step names an operation in its source description and each output names a facts path. `scripts/describe.py` refreshes the descriptor digests in `examples/listing.json` after a workflow changes. `scripts/resolve.py` resolves every workflow statically (facts documents only, no network) into `examples/effective/`, the input a client adapter reads first; `spec/recipe.md` is the recipe for such an adapter. `spec/coverage.md` maps the model configuration of models.dev, LiteLLM, Pi, Codex CLI, Claude Code, Gemini CLI, Aider, opencode, Cline, Roo Code, Kilo Code, Continue, Goose and Zed onto the facts schema.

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

Version 0 is a proposal and review is the work right now. Spec writers, researchers, and model or platform teams: bring a case this spec gets wrong, a client's or provider's customization, or a facts document for a route you serve.

- Email: northrup.james@gmail.com
- GitHub: [jnorthrup](https://github.com/jnorthrup) on [0xcopy/models-metadata](https://github.com/0xcopy/models-metadata) - issues and pull requests welcome.

## License

MIT. See [LICENSE](LICENSE).
