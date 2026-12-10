#!/usr/bin/env bash
# Codegen: the grammar a /models oracle validates keys against, from the normative schemas and the
# Arazzo sources (each workflow's declared outputs are the facts a route can fill).
#
#   scripts/grammar.sh [OUT]        default: integrations/grammar.v0.json
#
# jq only. No presentation output is touched.
set -euo pipefail
cd "$(dirname "$0")/.."
out=${1:-integrations/grammar.v0.json}
mkdir -p "$(dirname "$out")"

workflows=$(
  for f in arazzo/*/arazzo.json; do
    jq -c --arg path "$f" '{
      path: $path,
      workflowId: (.workflows[0].workflowId),
      outputs: ([.workflows[0].outputs | keys[]] | sort)
    }' "$f"
  done | jq -s 'sort_by(.path)'
)

jq -n -L scripts \
  --slurpfile facts schemas/facts.v0.json \
  --slurpfile listing schemas/listing.v0.json \
  --argjson workflows "$workflows" '
  include "grammar";
  {
    spec: "models-metadata v0",
    facts_schema: "schemas/facts.v0.json",
    listing_schema: "schemas/listing.v0.json",
    layers: ["model", "provider", "account"],
    top: (($facts[0].properties) | with_entries(select(.key | IN("layer", "as_of"))) | with_entries(.value |= node)),
    sections: (($facts[0].properties) | with_entries(select(.key | IN("layer", "as_of") | not)) | with_entries(.value |= node)),
    listing: ($listing[0] | node),
    defs: (($listing[0]["$defs"] // {}) | with_entries(.value |= node)),
    workflows: $workflows
  }
' > "$out"

# The same grammar flattened to paths, which is what a host integration embeds.
jq -r -L scripts '
 include "grammar";
 include "grammar-paths";
 . as $g
 | (["$schema\tstring\t\t", "layer\tstring\tmodel,provider,account\t", "as_of\tstring\t\tnullable"])
   + ([.top | to_entries[] | .key as $p | spec(.value; $g.defs; $p)])
   + ([.sections | to_entries[] | .key as $p | spec(.value; $g.defs; $p)])
   + ([.listing | spec(.; $g.defs; "")])
 | flatten
 | map(select(. != ""))
 # The three header rows above are authoritative; drop the schema-derived repeats of them.
 | to_entries
 | map(select(.key < 3 or ((.value | split("\t")[0]) | IN("$schema", "layer", "as_of") | not)))
 | .[].value
' "$out" > "${out%.json}.paths.tsv"

echo "wrote ${out%.json}.paths.tsv ($(wc -l < "${out%.json}.paths.tsv" | tr -d ' ') paths)"
