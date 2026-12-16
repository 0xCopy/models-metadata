#!/usr/bin/env bash
# Render the reader crosswalk: how each coding agent or client finds a model's context window for a custom
# OpenAI-compatible endpoint, from records whose permalinks were re-fetched at the pinned commit.
#   render-readers.sh <harnesses-dir> <harnesses.verify.tsv> <out.md>
# A row appears only when verify.sh marked its quote OK at the pinned SHA.
set -eu
DIR=${1:?harnesses dir}; VER=${2:?verify tsv}; OUT=${3:?out file}
ok() { awk -F'\t' -v s="$1" -v c="$2" '$1==s && $2==c {print $3; exit}' "$VER"; }
{
echo "# How clients find a model's context window"
echo
echo "For a custom OpenAI-compatible endpoint, as each project's code reads it at the commit named in the heading."
echo "Every line cites a file and line range at that commit; \`verify.sh\` re-fetched each permalink and found the quoted"
echo "text there. Rows that did not verify are left out."
for f in "$DIR"/*.json; do
  slug=$(basename "$f" .json)
  repo=$(jq -r '.repo' "$f"); sha=$(jq -r '.sha[0:10]' "$f"); lang=$(jq -r '.language // ""' "$f")
  echo
  echo "## $repo ($lang, $sha)"
  echo
  yes=$(jq -r 'if .asks_endpoint.yes then "yes" else "no" end' "$f")
  echo "Asks the endpoint for the window: **$yes**. $(jq -r '(.asks_endpoint.fields_read // []) | if length>0 then "Fields it reads: " + (map("`" + . + "`") | join(", ")) + "." else "" end' "$f")"
  n=$(jq '.context_resolution|length' "$f")
  i=0
  while [ "$i" -lt "$n" ]; do
    i=$((i+1))
    st=$(ok "$slug" "resolution#$i")
    [ "$st" = OK ] || continue
    jq -r --argjson i "$((i-1))" '.context_resolution[$i] | select(.case | test("^(custom endpoint|unknown fallback|explicit override)")) |
      "- " + .case + ": " + .behavior + " ([" + (.file // "source") + (if .lines then ":" + (.lines|tostring) else "" end) + "](" + .permalink + "))"' "$f"
  done
  st=$(ok "$slug" user_override)
  if [ "$st" = OK ]; then
    jq -r '.user_override | "- user setting: " + .setting + " ([source](" + .permalink_or_docs_url + "))"' "$f"
  fi
done
} > "$OUT"
echo "wrote $OUT ($(wc -l < "$OUT") lines)"
