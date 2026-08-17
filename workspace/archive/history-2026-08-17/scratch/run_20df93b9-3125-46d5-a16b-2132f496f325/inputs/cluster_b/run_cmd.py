#!/usr/bin/env python3
"""Resilient harness command runner: view -> command with fresh revision, retry on conflict."""
import subprocess
import sys
import json

HARNESS = "/data/WSH/liter-search/.claude/skills/literature-research/scripts/harness.py"
WORKSPACE = "/data/WSH/liter-search/workspace"
RUN_ID = "run_20df93b9-3125-46d5-a16b-2132f496f325"


def base_args(cmd, extra):
    # Positional command must come immediately after --workspace.
    return [
        "python", HARNESS, "--workspace", WORKSPACE, cmd,
        "--run-id", RUN_ID,
    ] + extra


def main():
    cmd = sys.argv[1]
    extra = sys.argv[2:]
    for attempt in range(12):
        v = subprocess.run(
            base_args("view", []), capture_output=True, text=True)
        try:
            view = json.loads(v.stdout)
            rev = view["result"]["state_revision"]
        except Exception as e:
            print(f"VIEW PARSE FAIL {attempt}: stdout={v.stdout[:200]!r} stderr={v.stderr[:200]!r}")
            continue
        r = subprocess.run(
            base_args(cmd, ["--expected-revision", str(rev)] + extra),
            capture_output=True, text=True)
        try:
            out = json.loads(r.stdout)
        except Exception:
            # Conflict errors are sometimes emitted on stderr.
            try:
                out = json.loads(r.stderr)
            except Exception:
                print(f"CMD OUTPUT NOT JSON {attempt}: stdout={r.stdout[:200]!r} stderr={r.stderr[:200]!r}")
                return 1
        if out.get("ok"):
            print(json.dumps(out.get("result", {}), ensure_ascii=False))
            return 0
        # Conflict: keep retrying.
        print(f"CONFLICT attempt {attempt}: {out.get('error', {}).get('message', '')[:120]}", file=sys.stderr)
    print("FAILED after 12 attempts", file=sys.stderr)
    return 1


if __name__ == "__main__":
    sys.exit(main())
