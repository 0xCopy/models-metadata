# mock-llm: a test host and a host probe

Two scripts, standard library only (Python 3.9 or newer), for testing an integration of the
[contract](../CONTRACT.md) from either end.

## `mock_llm.py`: a host for client tests

An OpenAI-compatible server whose `/v1/models` items carry `describedby` with an inline facts
document, the way the host rules ask. Chat and completion requests (streaming too) get a canned
answer; a request whose prompt plus `max_tokens` is over the published `limit.context` gets the
400 `context_length_exceeded` error a real server returns. A client that read the facts sizes its
requests to fit; a client that guessed a larger window gets the 400.

    python3 mock_llm.py --port 8000 --model mock-1 --context 3000 --output 256
    # listening http://127.0.0.1:8000      (first line on stdout; --port 0 picks a free port)

Pick an unusual `--context` (3000, 12345) so a test can tell the published number from a default.
The mock counts one token per 4 bytes of prompt text.

`--mode` sets how the listing carries the facts, one mode per client case:

| Mode | The listing item carries |
| --- | --- |
| `inline` | one descriptor with the bytes in `data` (the default, and what hosts serve) |
| `url` | one descriptor with `urls` only; the bytes at `/facts/<id>.json` |
| `both` | `data` and `urls` |
| `none` | no `describedby`: the client must behave as without the integration |
| `bad-digest`, `bad-size`, `bad-base64` | a descriptor the client must ignore, with a warning |
| `unknown-key` | facts with a member outside the grammar (`limit.served_context_tokens`): a warning, the rest is used |
| `yaml` | the facts as `application/yaml` |

Other flags: `--trained`, `--slots`, `--engine`, `--reply TEXT`, `--api-key KEY` (requires
`Authorization: Bearer KEY`), `--log FILE` (one JSON line per request: path, model, prompt tokens,
`max_tokens`, status). From Python:

```python
import mock_llm
server, url = mock_llm.serve([mock_llm.Model("mock-1", context=3000, output=256)], mode="inline")
...                      # point the client at url + "/v1"
server.host.log          # the requests it saw
server.shutdown()
```

## `probe.py`: a conformance check for hosts

    python3 probe.py http://127.0.0.1:8080 --expect-context 2048 --check-context

It reads the host's listing and, for each item, checks the descriptor (media type, `digest`,
`size`, base64 `data`), parses the facts, validates them against `schemas/facts.v0.json` (with
`jsonschema` when installed, else against the grammar table), compares `GET /v1/models/{id}` where
the host serves it, and with `--expect-context N` checks the published number. `--check-context`
sends one chat request a little over `limit.context` and reports what the host did: `enforced` (an
error), `truncated` (answered within the limit) or `accepted` (answered with more prompt tokens
than the published limit, which fails the probe).

One JSON line per item; exit 0 when every item passes, 1 on a failure, 2 when no item carries
`describedby`.

## Self-test

`tests/test_integrations.py` in this repository runs every mode of the mock through the probe.
