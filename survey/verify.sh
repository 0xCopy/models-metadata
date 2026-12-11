#!/usr/bin/env bash
# Re-fetch every page a survey record cites and check that the quoted text is on it.
#
#   survey/verify.sh sources [records-dir] [out.tsv]    records/sources/*.json: what each API publishes
#   survey/verify.sh readers [records-dir] [out.tsv]    records/readers/*.json: what each client's code does
#
# Needs bash, curl, jq, perl and shasum. Pages are cached in $VERIFY_CACHE (default $TMPDIR/survey-cache).
# One row per claim, with a status:
#   OK         the quote is on the page, word for word
#   LOOSE      the same letters and digits, different punctuation or markup
#   NEARBY     (readers) the quote is in the file, outside the cited lines
#   MISS       the page was fetched and the quote is not on it
#   NOFETCH    the page could not be fetched
#   NOQUOTE    the record gives no quote
#   NOT_PINNED (readers) the permalink is not at the record's commit
#   UNVERIFIED the record says it could not find the field; nothing to check
#   ABSENT:<s> the record cites a page as showing a field is absent; <s> is the status of its quote
#   NOURL      the record names no page (a sample row: PARTIAL means some excerpt lines are on the page, MISS none)
set -u
HERE=$(cd "$(dirname "$0")" && pwd)
MODE=${1:?usage: survey/verify.sh sources|readers [records-dir] [out.tsv]}
DIR=${2:-$HERE/records/$MODE}
OUT=${3:-${TMPDIR:-/tmp}/survey-$MODE.verify.tsv}
CACHE=${VERIFY_CACHE:-${TMPDIR:-/tmp}/survey-cache}; mkdir -p "$CACHE"
UA='Mozilla/5.0 (Macintosh; Intel Mac OS X) models-metadata-survey-verify'

key() { printf %s "$1" | shasum | cut -c1-16; }

# page text with tags and scripts removed, entities decoded and whitespace collapsed
norm() { perl -CSD -0pe 's/<script\b.*?<\/script>//gis; s/<style\b.*?<\/style>//gis; s/<[^>]+>/ /g; s/&nbsp;/ /g; s/&lt;/</g; s/&gt;/>/g; s/&quot;/"/g; s/&#39;|&#x27;/\x27/g; s/&amp;/&/g; s/\s+/ /g'; }
# the same with JSON string escapes undone (pages that embed their content in a JSON blob)
unesc() { perl -CSD -pe 's/\\"/"/g; s/\\u003c/</g; s/\\u003e/>/g; s/\\u0026/&/g; s/\\\//\//g; s/\\n/ /g; s/\s+/ /g'; }
# letters and digits only, lower case: survives markdown, punctuation and quoting differences
loose() { perl -CSD -0pe '$_=lc; s/[^\p{L}\p{N}]+//g'; }
squash() { perl -CSD -0pe 's/\s+/ /g; s/^ //; s/ $//'; }

fetch() { # url -> path of the cached body ("" when it could not be fetched)
  local u="$1" f; f="$CACHE/$(key "$u")"
  [ -s "$f.raw" ] || curl -sSL --max-time 60 -A "$UA" "$u" -o "$f.raw" 2>/dev/null || true
  [ -s "$f.raw" ] || { printf ''; return; }
  if [ ! -s "$f.n" ]; then norm < "$f.raw" > "$f.n"; unesc < "$f.n" > "$f.u"; loose < "$f.raw" > "$f.l"; fi
  printf %s "$f"
}

check_page() { # url quote -> status
  local u="$1" q="$2" f nq lq
  [ -n "$q" ] || { echo NOQUOTE; return; }
  f=$(fetch "$u"); [ -n "$f" ] || { echo NOFETCH; return; }
  nq=$(printf %s "$q" | squash)
  if grep -qF -- "$nq" "$f.n" || grep -qF -- "$nq" "$f.u"; then echo OK; return; fi
  lq=$(printf %s "$q" | loose)
  if [ "${#lq}" -ge 8 ] && grep -qF -- "$lq" "$f.l"; then echo LOOSE; return; fi
  echo MISS
}

raw_url() { printf %s "${1%%#*}" | sed -E 's#https://github.com/([^/]+/[^/]+)/blob/#https://raw.githubusercontent.com/\1/#'; }

check_permalink() { # github blob permalink, quote -> OK (in the cited lines) / NEARBY (elsewhere in the file) / MISS
  local p="$1" q="$2" ru frag a b f slice lq
  [ -n "$q" ] || { echo NOQUOTE; return; }
  case "$p" in https://github.com/*/blob/*) ;; *) echo NOFETCH; return;; esac
  ru=$(raw_url "$p"); frag="${p#*#}"; [ "$frag" = "$p" ] && frag=""
  a=$(printf %s "$frag" | sed -nE 's/^L([0-9]+).*/\1/p'); b=$(printf %s "$frag" | sed -nE 's/^L[0-9]+-L([0-9]+)$/\1/p')
  f=$(fetch "$ru"); [ -n "$f" ] || { echo NOFETCH; return; }
  lq=$(printf %s "$q" | loose)
  [ "${#lq}" -ge 6 ] || { echo MISS; return; }
  if [ -n "$a" ]; then
    slice=$(sed -n "${a},${b:-$a}p" "$f.raw" | loose)
    if printf %s "$slice" | grep -qF -- "$lq"; then echo OK; return; fi
  fi
  if grep -qF -- "$lq" "$f.l"; then echo NEARBY; return; fi
  echo MISS
}

row() { printf '%s\t%s\t%s\t%s\t%s\n' "$1" "$2" "$3" "$4" "$5" >> "$OUT"; }
: > "$OUT"; printf 'slug\tclaim\tstatus\tdetail\turl\n' >> "$OUT"

if [ "$MODE" = sources ]; then
  for f in "$DIR"/*.json; do
    [ -f "$f" ] || continue
    slug=$(basename "$f" .json)
    jq -e . "$f" >/dev/null 2>&1 || { row "$slug" file INVALID_JSON "" ""; continue; }
    for field in listing context max_output input_modalities capabilities price; do
      v=$(jq -c --arg k "$field" '.[$k] // null' "$f")
      if [ "$v" = null ]; then row "$slug" "$field" NULL "no evidence given" ""; continue; fi
      if [ "$(printf %s "$v" | jq -r '.unverified // false')" = true ]; then
        row "$slug" "$field" UNVERIFIED "$(printf %s "$v" | jq -r '(.tried // [])|join(" ")')" ""; continue
      fi
      if [ "$(printf %s "$v" | jq -r 'has("absent_in")')" = true ]; then
        u=$(printf %s "$v" | jq -r '.absent_in'); q=$(printf %s "$v" | jq -r '.quote // ""')
        row "$slug" "$field" "ABSENT:$(check_page "$u" "$q")" "absence cited, quote on page" "$u"; continue
      fi
      u=$(printf %s "$v" | jq -r '.url // ""'); q=$(printf %s "$v" | jq -r '.quote // ""')
      p=$(printf %s "$v" | jq -r '.path // ""'); m=$(printf %s "$v" | jq -r '.meaning // ""')
      [ -n "$u" ] || { row "$slug" "$field" NOURL "$p" ""; continue; }
      row "$slug" "$field" "$(check_page "$u" "$q")" "$p | $m" "$u"
    done
    su=$(jq -r '.sample.url // ""' "$f")
    if [ -n "$su" ]; then
      tot=0; hit=0
      while IFS= read -r line; do
        lq=$(printf %s "$line" | loose); [ "${#lq}" -ge 12 ] || continue
        tot=$((tot+1)); sf=$(fetch "$su")
        if [ -n "$sf" ] && grep -qF -- "$lq" "$sf.l"; then hit=$((hit+1)); fi
      done < <(jq -r '.sample.excerpt // ""' "$f")
      st=MISS; [ "$tot" -gt 0 ] && [ "$hit" -eq "$tot" ] && st=OK
      [ "$tot" -gt 0 ] && [ "$hit" -ne "$tot" ] && [ "$hit" -gt 0 ] && st=PARTIAL
      row "$slug" sample "$st" "$hit of $tot excerpt lines on the page" "$su"
    else
      row "$slug" sample NOURL "" ""
    fi
  done
else
  for f in "$DIR"/*.json; do
    [ -f "$f" ] || continue
    slug=$(basename "$f" .json)
    jq -e . "$f" >/dev/null 2>&1 || { row "$slug" file INVALID_JSON "" ""; continue; }
    sha=$(jq -r '.sha' "$f")
    n=0
    while IFS= read -r e; do
      n=$((n+1)); p=$(printf %s "$e" | jq -r '.permalink // ""'); q=$(printf %s "$e" | jq -r '.quote // ""')
      case "$p" in *"/blob/$sha/"*) ;; *) row "$slug" "resolution#$n" NOT_PINNED "$p" ""; continue;; esac
      row "$slug" "resolution#$n" "$(check_permalink "$p" "$q")" "$(printf %s "$e" | jq -r '.case // ""')" "$p"
    done < <(jq -c '.context_resolution[]?' "$f")
    ae=$(jq -c '.asks_endpoint // {}' "$f")
    if [ "$(printf %s "$ae" | jq -r '.yes // false')" = true ]; then
      p=$(printf %s "$ae" | jq -r '.permalink // ""'); q=$(printf %s "$ae" | jq -r '.quote // ""')
      row "$slug" asks_endpoint "$(check_permalink "$p" "$q")" "$(printf %s "$ae" | jq -r '(.fields_read // [])|join(",")')" "$p"
    fi
    uo=$(jq -c '.user_override // {}' "$f"); uu=$(printf %s "$uo" | jq -r '.permalink_or_docs_url // ""'); uq=$(printf %s "$uo" | jq -r '.quote // ""')
    if [ -n "$uu" ]; then
      case "$uu" in https://github.com/*/blob/*) s=$(check_permalink "$uu" "$uq");; *) s=$(check_page "$uu" "$uq");; esac
      row "$slug" user_override "$s" "$(printf %s "$uo" | jq -r '.setting // ""')" "$uu"
    fi
    pp=$(jq -r '.policy.permalink // ""' "$f"); pq=$(jq -r '.policy.quote // ""' "$f")
    if [ -n "$pp" ]; then
      row "$slug" policy "$(check_permalink "$pp" "$pq")" "$(jq -r '.policy.what // ""' "$f")" "$pp"
    fi
  done
fi

echo "wrote $OUT"
awk -F'\t' 'NR>1{c[$3]++} END{for(k in c) printf "  %-22s %d\n", k, c[k]}' "$OUT" | sort
