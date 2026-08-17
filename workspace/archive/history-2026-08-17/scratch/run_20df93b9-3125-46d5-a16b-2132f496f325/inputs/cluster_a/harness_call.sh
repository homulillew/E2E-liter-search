#!/usr/bin/env bash
# Resilient harness caller: reads fresh state_revision, then issues the command,
# retrying on RevisionConflictError up to 8 times.
set -u
WS="/data/WSH/liter-search/workspace"
RUN="run_20df93b9-3125-46d5-a16b-2132f496f325"
HARNESS="/data/WSH/liter-search/.claude/skills/literature-research/scripts/harness.py"

attempt=0
while [ "$attempt" -lt 8 ]; do
  attempt=$((attempt+1))
  REV=$(python "$HARNESS" --workspace "$WS" view --run-id "$RUN" 2>/dev/null | python -c "import sys,json; d=json.load(sys.stdin); print(d['result']['state_revision'])")
  if [ -z "$REV" ]; then echo "VIEW_FAILED"; exit 2; fi
  OUT=$(python "$HARNESS" --workspace "$WS" "$@" --run-id "$RUN" --expected-revision "$REV" 2>&1)
  if echo "$OUT" | grep -q "RevisionConflictError"; then
    continue
  fi
  echo "$OUT"
  exit 0
done
echo "RETRY_EXHAUSTED after $attempt attempts"
exit 3
