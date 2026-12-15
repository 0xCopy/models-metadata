# The integration contract, v0

One job: the facts only a host knows about how it serves a model - above all the context a request
may use - reach the client through the `/models` listing the client already calls. A host publishes,
a client reads. Both handle one member of a listing item, `describedby`
([schemas/listing.v0.json](../schemas/listing.v0.json)), and one document, a facts document
([schemas/facts.v0.json](../schemas/facts.v0.json)).

The key words MUST, SHOULD and MAY are used as in RFC 2119.

## What travels

A listing item, as a host serves it (the native members are the host's own and stay as they were):

```json
{
  "id": "qwen3-8b-q4_k_m.gguf",
  "object": "model",
  "created": 1764633600,
  "owned_by": "llamacpp",
  "describedby": [
    {
      "mediaType": "application/json",
      "digest": "sha256:<64 hex digits of the bytes below>",
      "size": 193,
      "data": "<the same bytes, base64>"
    }
  ]
}
```

and the bytes `data` decodes to:

```json
{"$schema":"https://0xcopy.github.io/models-metadata/schemas/facts.v0.json","layer":"provider",
 "limit":{"context":8192,"trained_context":40960},
 "rate_limits":{"concurrency":{"slots":4,"scope":"deployment"}},
 "deployment":{"engine":"llama.cpp","format":"gguf"}}
```

## Host rules

- **H1.** For each item of the listing it serves at `/v1/models` (and `/models`, and
  `/v1/models/{id}` where it serves that), a host that knows how it serves the model MUST add
  `describedby` holding one descriptor of its facts document for that model. It MUST NOT change,
  remove or rename a native member.
- **H2.** The facts document is a JSON object with `"$schema"` set to the facts schema URL above and
  `"layer": "provider"`, followed only by facts read from the host's running configuration at the
  time of the response. A host MUST NOT write a guess, a placeholder or a default it does not apply;
  a value it does not know has no member.
- **H3.** The members a host typically knows, and what they mean:

  | Member | Meaning |
  | --- | --- |
  | `limit.context` | The most tokens one request may hold, prompt and completion together, as served now. A host that splits its context across parallel slots publishes one slot's share. |
  | `limit.output` | A cap on completion tokens that the host enforces. Not a default length. |
  | `limit.trained_context` | The model's trained context length, read from the weights' metadata. |
  | `rate_limits.concurrency.slots` | Decode slots that serve requests in parallel, with `"scope": "deployment"`. |
  | `deployment.engine`, `deployment.format`, `deployment.quantization`, `deployment.size_bytes` | The serving engine's name, the weights' file format, their quantization, their size in bytes. |
  | `identity.parameters` | The model's parameter count. |

  A proxy is a host to its callers: it publishes what its own configuration says about a
  deployment (for example the limits and prices configured for it). It MAY read its upstream's
  facts as a client.
- **H4.** The descriptor MUST have `mediaType` `application/json`, `digest` `sha256:` followed by the 64 lowercase hex digits of the SHA-256 of the exact bytes, and `size` the byte length. It MUST carry the same bytes either inline as `data` (base64, RFC 4648 section 4, padded) or at one or more `urls`, and MAY carry both. Inline is the convenient form - the document travels with the listing - but it is not required: a host serving many models may publish `urls` only, and a client reads either (C2).
- **H5.** Publishing the facts MUST NOT fail the listing. An error while building them drops
  `describedby` from that item, the host logs a warning, and the item is served as before.
- **H6.** A host integration is tested: read the bytes from `data` or `urls`, check `digest` and `size`, and check each
  value equals the running configuration. `mock-llm/probe.py` checks H1-H4 against a running host.

## Client rules

- **C1.** Where a client already reads a listing (model discovery, or a probe for limits), it looks
  at the item of the model in use and takes the first descriptor in `describedby` whose `mediaType`,
  parameters aside, is `application/json` or `application/yaml`.
- **C2.** The bytes are `data` when present, else the first of `urls`, fetched with a short timeout
  and without the credentials of the listing's origin unless the URL has the same origin. The client
  checks `size` and `digest` over the bytes as received, never over a re-serialization; a mismatch is
  a warning and the descriptor is ignored.
- **C3.** The client parses the bytes (JSON; YAML where it has a parser). It MUST check the type of
  each member it reads (for example that `limit.context` is a non-negative integer) and ignore a
  member of the wrong type with a warning. It MAY check the rest leniently against the grammar
  ([grammar.v0.paths.tsv](grammar.v0.paths.tsv), one line per known path, and the checkers in
  [oracle/](oracle/)); an unknown member, a wrong type or a value outside an enum is then a warning,
  never an error, and the document is kept as it is.
- **C4.** `limit.context` becomes the model's context window in the client, and `limit.output` its
  output cap. Precedence: the user's explicit configuration, then the host's facts, then the
  client's bundled catalog or built-in default.
- **C5.** Any failure (no `describedby`, bad base64, a network error, bytes that do not parse) leaves
  the client behaving exactly as it does without the integration, plus at most one warning.
- **C6.** A client integration is tested: unit tests for decoding, verification and precedence, and
  one test against an in-process mock host whose listing carries a descriptor.
  `mock-llm/mock_llm.py` is such a host, for end-to-end runs outside a client's own test suite.

## The kit

- [`mock-llm/mock_llm.py`](mock-llm/mock_llm.py): a mock OpenAI-compatible host that follows the host
  rules, with a mode for each client failure case (no descriptor, URL only, bad digest, bad size, bad
  base64, an unknown member, YAML). It answers chat and completion requests with canned text and
  refuses a request over its published context with the 400 a real server returns, so a client test
  can show the client sized its request from the facts.
- [`mock-llm/probe.py`](mock-llm/probe.py): a conformance probe for hosts. It reads a live listing,
  checks every descriptor against H1-H4, validates the facts against the schema, and with
  `--expect-context N` checks the published number.
- [`oracle/`](oracle/): the lenient check of C3 in several languages, reading the grammar table.
