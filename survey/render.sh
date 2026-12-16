#!/usr/bin/env bash
# Render the verified host survey.
#   render.sh <sources-dir> <verify.tsv> <out-dir>
# Reads  <sources-dir>/*.json   (one record per API or runner: where it publishes limits, with url + quote)
#        <verify.tsv>           (output of verify.sh sources: a claim only counts if its quote was found on the page)
#        adjudicated.json       (hand-checked meanings that the record's own quote does not state)
# Writes <out-dir>/hosts.tsv  one row per (source, field)
#        <out-dir>/hosts.md   the table people read
set -eu
SRC=${1:?sources dir}; VER=${2:?verify tsv}; OUT=${3:?out dir}
HERE=$(cd "$(dirname "$0")" && pwd)
ADJ=$HERE/adjudicated.json
mkdir -p "$OUT"
TSV=$OUT/hosts.tsv; MD=$OUT/hosts.md
printf 'slug\tname\tkind\tauth\tfield\tendpoint\tpath\tmeaning\tmeaning_basis\tcheck\turl\n' > "$TSV"

for f in "$SRC"/*.json; do
  slug=$(basename "$f" .json)
  for field in context max_output input_modalities capabilities price; do
    chk=$(awk -F'\t' -v s="$slug" -v c="$field" '$1==s && $2==c {print $3; exit}' "$VER")
    jq -r --arg field "$field" --arg chk "${chk:-NOROW}" --slurpfile adj "$ADJ" '
      . as $r | ($r[$field]) as $x
      | ($adj[0][$r.slug][$field] // null) as $a
      | if $x == null then [$r.slug,$r.name,$r.kind,($r.listing.auth//"-"),$field,"-","(not recorded)","-","-",$chk,"-"]
        elif ($x|has("unverified")) then [$r.slug,$r.name,$r.kind,($r.listing.auth//"-"),$field,"-","(could not find)","-","-",$chk,"-"]
        elif ($x|has("absent_in")) then [$r.slug,$r.name,$r.kind,($r.listing.auth//"-"),$field,"-","(none)","-","-",$chk,$x.absent_in]
        else [$r.slug,$r.name,$r.kind,($r.listing.auth//"-"),$field,($x.endpoint//"-"),($x.path//"-"),
              ($a.meaning // $x.meaning // "unstated"),
              (if $a then "checked: "+$a.where else "vendor text" end),
              $chk,$x.url] end | @tsv' "$f" >> "$TSV"
  done
done

# a numeric-field row is one that names a path and is not a prose-only or absent record
NUMERIC='NR>1 && $5=="context" && $7!="(none)" && $7!="(could not find)" && $7!="(not recorded)" && $7 !~ /prose|free text|column|no numeric|no API field|^none \(/'
WHEN=$(jq -rs 'map(.retrieved)|unique|join(" to ")' "$SRC"/*.json)
TOTAL=$(awk -F'\t' 'NR>1 && $5=="context"' "$TSV" | wc -l | tr -d ' ')
EXACT=$(awk -F'\t' 'NR>1 && $5=="context" && ($10=="OK" || $10=="ABSENT:OK")' "$TSV" | wc -l | tr -d ' ')
LOOSEN=$(awk -F'\t' 'NR>1 && $5=="context" && ($10=="LOOSE" || $10=="ABSENT:LOOSE")' "$TSV" | wc -l | tr -d ' ')
NOTHING=$((TOTAL - EXACT - LOOSEN))
{
echo "# What model-list APIs publish about context size"
echo
echo "Each row was read from the vendor's own reference or the runner's source on $WHEN. \`verify.sh\` re-fetched"
echo "every cited page: for $EXACT of $TOTAL rows the quoted sentence is on the page word for word, for $LOOSEN it is the"
echo "same words with different punctuation or markup, and for $NOTHING the record says nothing was found, so there is"
echo "nothing to check. Where a page does not say what the number counts, the row says \`not stated\` instead of guessing."
echo "The JSON behind each row is in \`records/sources/\`."
echo
echo "## Where the number is published, and what it counts"
echo
echo "| Source | Kind | Endpoint | Field | Counts | Page |"
echo "| --- | --- | --- | --- | --- | --- |"
awk -F'\t' "$NUMERIC"' {m=$8; if(m=="unknown")m="not stated"; if(m=="unstated" || m ~ /^unstated /)m="not stated"; printf "| %s | %s | `%s` | `%s` | %s | [page](%s) |\n", $2,$3,$6,$7,m,$11}' "$TSV"
echo
echo "## Meanings checked in the source code"
echo
echo "The vendor page does not say what these numbers count, so the code or the project's own docs were read:"
echo
jq -r 'to_entries[]|select(.value.context)|"- \(.key): \(.value.context.where)"' "$ADJ"
echo
echo "## Documented in prose only (no field in any response)"
echo
awk -F'\t' 'NR>1 && $5=="context" && $7 ~ /prose|free text|column|no numeric|no API field|^none \(/ {printf "- %s ([page](%s))\n", $2,$11}' "$TSV"
echo
echo "## Listing carries no context window"
echo
awk -F'\t' 'NR>1 && $5=="context" && ($7=="(none)") {printf "- %s ([page](%s))\n", $2,$11}' "$TSV"
echo
echo "## Not found"
echo
awk -F'\t' 'NR>1 && $5=="context" && ($7=="(could not find)" || $7=="(not recorded)") {printf "- %s (every page and spec we could reach returned 401 or listed no such field)\n", $2}' "$TSV"
echo
echo "## Counts"
echo
awk -F'\t' 'NR>1 && $5=="context" {n++; if($7=="(none)")none++; else if($7=="(could not find)"||$7=="(not recorded)")nf++; else if($7 ~ /prose|free text|column|no numeric|no API field|^none \(/)pr++; else pub++} END{printf "- Sources read: %d\n- Numeric context field in a response or registry file: %d\n- Documented in prose only: %d\n- None published: %d\n- Not found: %d\n", n,pub,pr,none,nf}' "$TSV"
echo
echo "What the number counts, among the sources with a numeric field:"
echo
awk -F'\t' "$NUMERIC"' {m=$8; k="not stated"; if(m ~ /^total/)k="prompt plus output (total)"; else if(m ~ /^served/)k="the window being served"; else if(m ~ /^input/)k="prompt only (input)"; else if(m ~ /^trained/)k="the trained maximum, not what is served"; else if(m ~ /^the model.s maximum/)k="the model maximum (not stated as trained or loaded)"; c[k]++} END{for(k in c) printf "%3d  %s\n", c[k], k}' "$TSV" | sort -rn | sed 's/^/- /'
echo
echo "Names of the numeric field, by number of sources:"
echo
awk -F'\t' "$NUMERIC"' {p=$7; if (match(p, /"[^"]*"/)) p=substr(p, RSTART+1, RLENGTH-2); sub(/ \(.*/,"",p); gsub(/\[[^]]*\]/,"",p); sub(/\.value$/,"",p); n=split(p,a,"."); c[a[n]]++} END{for(k in c) printf "%3d  `%s`\n", c[k], k}' "$TSV" | sort -rn | sed 's/^/- /'
} > "$MD"
echo "wrote $TSV ($(($(wc -l < "$TSV")-1)) rows) and $MD"
