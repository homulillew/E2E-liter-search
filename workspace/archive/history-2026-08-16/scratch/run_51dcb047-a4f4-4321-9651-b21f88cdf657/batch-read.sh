#!/usr/bin/env bash
# Batch reader: inspect-source + read Method + read Experiments for one paper.
# Usage: batch-read.sh RUN_ID CURRENT_REVISION PAPER_REF [EXTRA_SECTION]
# Prints a compact summary (outline + section contents truncated).
set -u
HARNESS="/data/WSH/liter-search/.claude/skills/literature-research/scripts/harness.py"
WS="/data/WSH/liter-search/workspace"
RUN="$1"; REV="$2"; PAPER="$3"; EXTRA="${4:-}"

INSPECT=$(python "$HARNESS" --workspace "$WS" inspect-source --run-id "$RUN" --expected-revision "$REV" --paper-ref "$PAPER" 2>&1)
echo "=== INSPECT ==="
echo "$INSPECT" | python3 -c "
import json,sys
try:
    d=json.load(sys.stdin)
    r=d['result']
    print('revision:', r.get('state_revision'))
    for s in r['outline']['sections']:
        print('SEC:', s['title'], '=>', s['locator']['value'])
    print('tokens:', r['outline']['total_tokens'])
except Exception as e:
    print('INSPECT_PARSE_FAIL', e)
"
REV2=$(echo "$INSPECT" | python3 -c "
import json,sys
try:
    d=json.load(sys.stdin); print(d['result'].get('state_revision'))
except Exception: print('')
")
if [ -z "$REV2" ]; then echo "NO REVISION FROM INSPECT"; exit 1; fi

for SEC in "Method" "Experiments" "$EXTRA"; do
  [ -z "$SEC" ] && continue
  OUT=$(python "$HARNESS" --workspace "$WS" read-source --run-id "$RUN" --expected-revision "$REV2" --paper-ref "$PAPER" --locator-kind section --locator-value "$SEC" 2>&1)
  echo "=== SECTION: $SEC ==="
  echo "$OUT" | python3 -c "
import json,sys
try:
    d=json.load(sys.stdin)
    r=d['result']
    print('revision:', r.get('state_revision'))
    content=r['source_content'].get('content','') if isinstance(r.get('source_content'),dict) else str(r.get('source_content'))
    print(content[:6500])
except Exception as e:
    print('READ_PARSE_FAIL', e)
    print(sys.stdin.read()[:300] if False else '')
"
  REV2=$(echo "$OUT" | python3 -c "
import json,sys
try:
    d=json.load(sys.stdin); print(d['result'].get('state_revision'))
except Exception: print('')
")
  [ -z "$REV2" ] && REV2=""
done
echo "=== END revision=$REV2 ==="
