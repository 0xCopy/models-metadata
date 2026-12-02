# models-metadata

A proposal for describing how a route serves a model (limits, controls, caching, prices, sessions, benchmarks) as [Arazzo 1.1](https://spec.openapis.org/arazzo/v1.1.0.html) workflows over the OpenAPI descriptions providers already publish.

- Specification: [spec/profile.md](spec/profile.md)
- Schemas: [schemas/](schemas/) (facts, benchmarks, listing extension)
- Workflows: [arazzo/](arazzo/)
- Examples: [examples/](examples/)

Status: version 0, not deployed by any provider. Facts in the examples were read from the cited pages on 2026-12-02.

## Checks

    python -m pip install jsonschema pytest
    python -m pytest tests

The tests validate the schemas, every example, and every workflow against the published Arazzo 1.1 schema, and check that each step names an operation in its source description and each output names a facts path. `scripts/describe.py` refreshes the descriptor digests in `examples/listing.json` after a workflow changes. `scripts/resolve.py` resolves every workflow statically (facts documents only, no network) into `examples/effective/`, the input a client adapter reads first; `spec/recipe.md` is the recipe for such an adapter. `spec/coverage.md` maps the model configuration of models.dev, LiteLLM, Pi, Codex CLI, Claude Code, Gemini CLI, Aider, opencode, Cline, Roo Code, Kilo Code, Continue, Goose and Zed onto the facts schema.

`spec/codegen.md` is the contract for the code generators (Python and JS) that turn route profiles into code a client calls when it sends a request; `codegen/vectors.json` holds the cases both must pass.

## License

MIT. See [LICENSE](LICENSE).
