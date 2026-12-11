#!/usr/bin/env bash
# Consistency lint for the integration fixtures: integrations/*/server/{facts,listing}.json
#
#   scripts/lint-fixtures.sh [slug ...]      (no arguments: every integration)
#
# Exits 1 and prints one line per problem. Needs bash, jq, shasum.
# What it catches, each of which a maintainer or review bot has already flagged on a filed example:
#   embedded    an inline descriptor whose bytes, digest or size differ from facts.json
#   id          no listing item whose id is the facts scope.model (or ends with /<scope.model>)
#   limits      limit.input or limit.output larger than limit.context
#   residue     limit.input 922000 on a model other than gpt-6.1-sol: the worked example's number
#   foreign     the worked example's model name inside another model's facts
#   source      basis published on a section that names no http(s) source
set -u
cd "$(dirname "$0")/.."
TEMPLATE_MODEL=gpt-6.1-sol
TEMPLATE_INPUT=922000

if [ "$#" -gt 0 ]; then slugs=("$@"); else slugs=(); for d in integrations/*/server; do slugs+=("$(basename "$(dirname "$d")")"); done; fi

out=$(mktemp); trap 'rm -f "$out"' EXIT
checked=0
for slug in "${slugs[@]}"; do
  f=integrations/$slug/server/facts.json; l=integrations/$slug/server/listing.json
  [ -f "$f" ] || continue
  checked=$((checked+1))
  if ! jq -e . "$f" >/dev/null 2>&1; then echo "$slug: facts.json is not JSON" >> "$out"; continue; fi
  if [ ! -f "$l" ] || ! jq -e . "$l" >/dev/null 2>&1; then echo "$slug: listing.json is missing or not JSON" >> "$out"; continue; fi

  model=$(jq -r '.scope.model // empty' "$f")
  want=sha256:$(shasum -a 256 "$f" | cut -d' ' -f1); size=$(wc -c < "$f" | tr -d ' ')

  # embedded: every inline descriptor carries exactly the bytes of facts.json
  jq -r '.data[]? | .describedby[]? | select(.data != null) | [.digest, (.size|tostring)] | @tsv' "$l" |
  while IFS=$'\t' read -r dig sz; do
    [ "$dig" = "$want" ] || echo "$slug: embedded: descriptor digest $dig is not facts.json ($want)" >> "$out"
    [ "$sz" = "$size" ] || echo "$slug: embedded: descriptor size $sz is not facts.json ($size)" >> "$out"
  done
  jq -j '.data[]? | .describedby[]? | select(.data != null) | .data | @base64d' "$l" 2>/dev/null | cmp -s - "$f" ||
    jq -e '[.data[]? | .describedby[]? | select(.data != null)] | length == 0' "$l" >/dev/null ||
    echo "$slug: embedded: the inline data does not decode to the bytes of facts.json" >> "$out"

  # id: the listing item is the model the facts describe
  if [ -n "$model" ]; then
    jq -e --arg m "$model" '[.data[]? | .id | select(. == $m or endswith("/" + $m))] | length > 0' "$l" >/dev/null ||
      echo "$slug: id: no listing item is $model" >> "$out"
  fi

  # limits: a prompt cannot be larger than the window
  jq -e '(.limit // {}) as $x | ($x.context == null) or ((($x.input // 0) <= $x.context) and (($x.output // 0) <= $x.context))' "$f" >/dev/null ||
    echo "$slug: limits: limit.input or limit.output is larger than limit.context" >> "$out"

  # residue: the worked example's numbers and name belong to the worked example
  if [ "$model" != "$TEMPLATE_MODEL" ]; then
    jq -e --argjson n "$TEMPLATE_INPUT" '(.limit.input // 0) != $n' "$f" >/dev/null ||
      echo "$slug: residue: limit.input is $TEMPLATE_INPUT, the $TEMPLATE_MODEL number, on ${model:-an unscoped model}" >> "$out"
    grep -q "$TEMPLATE_MODEL" "$f" && echo "$slug: foreign: facts.json names $TEMPLATE_MODEL but describes ${model:-an unscoped model}" >> "$out"
  fi

  # source: a claim of published values names the page it was read from (reported means the provider's API for this
  # account, so it needs no URL)
  jq -e '[.. | objects | select(.basis == "published") | select(((.source // "") | startswith("http")) | not)] | length == 0' "$f" >/dev/null ||
    echo "$slug: source: a section marked published names no http(s) source" >> "$out"
done

if [ -s "$out" ]; then sort "$out"; echo "lint-fixtures: $(wc -l < "$out" | tr -d ' ') problem(s) in $checked fixture pair(s)"; exit 1; fi
echo "lint-fixtures: $checked fixture pair(s) ok"
