# Survey: how model-list APIs and clients handle context size

Read on 2026-12-11. Nothing here is a benchmark and no client was run: the host rows come from each vendor's
own reference pages (and a few unauthenticated listings), the client rows from each project's source at one commit.

- [hosts.md](hosts.md): 48 model-list APIs and runners. Where each publishes a context size, what the number
  counts, and the vendor's own sentence with its page. [hosts.tsv](hosts.tsv) is the same data, one row per field.
- [readers.md](readers.md): 19 records for 18 repositories (agents, clients and LiteLLM). How each finds a model's
  context window for a custom OpenAI-compatible endpoint, with a file and line permalink at one commit per record.
- [listings/](listings/): the first items of nine public listings that need no key, exactly as the servers sent them,
  with the URL, the time, the size and the SHA-256 of the full response ([fixtures.tsv](listings/fixtures.tsv)).
- [records/](records/): the JSON behind every row. Each claim carries its page and a verbatim quote.

Many of these APIs need a key. For those, a row rests on the vendor's reference page (the field and its
description), not on a live response. A row says `vendor text` when the vendor's page states what the number
counts, and `checked` when we had to read the project's code or its own docs to say.

## Check it

    survey/verify.sh sources     # re-fetch every page cited in records/sources and look for the quote
    survey/verify.sh readers     # the same for the permalinks in records/readers, at their pinned commits

Needs bash, curl, jq, perl and shasum; each run takes about a minute. A row can come back `MISS` or `NOFETCH`;
the pages move, so a miss on a later date means the page changed or went away, not that the row was invented.
`survey/render.sh` and `survey/render-readers.sh` rebuild the two tables from the records and a verify run.

## Corrections

If a row is wrong, say so in an issue with the page that shows it, and the record gets fixed.
