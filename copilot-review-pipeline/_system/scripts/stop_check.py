#!/usr/bin/env python3
"""
agentStop hook: runs when the agent wants to finish.

If a bundle is still half-done (stage 1 or stage 2 "in progress"), the agent forgot to run
complete-stage1 / complete-stage2, or gave up silently. We block the stop once or twice and
tell it what to do. After MAX_BLOCKS we let it stop anyway, so it can never loop forever;
the bundle then stays visible as "in progress" for the human (pipeline.py status).

Protocol: print {"decision": "block", "reason": "..."} to force another turn. Empty output = allow.
VERIFY ON YOUR FIRST TEST RUN that your Copilot version honours this output (see README).
"""
from __future__ import annotations

import json
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
MAX_BLOCKS = 2

NEXT_STEP = {
    "stage1-in-progress": "fill in REVIEW.md and CHANGELOG.md, then run: python3 _system/scripts/pipeline.py complete-stage1 \"{b}\"",
    "stage2-in-progress": "fill in QUALITY-CHECK.md, then run: python3 _system/scripts/pipeline.py complete-stage2 \"{b}\"",
}


def main() -> None:
    try:
        payload = json.loads(sys.stdin.read() or "{}")
    except json.JSONDecodeError:
        payload = {}
    session = str(payload.get("sessionId") or payload.get("session_id") or "unknown")
    counter = Path(tempfile.gettempdir()) / f"review-pipeline-stop-{session}.count"

    unfinished = []
    for status in sorted((ROOT / "02-reviewed").glob("*/status.json")):
        try:
            stage = json.loads(status.read_text(encoding="utf-8")).get("stage")
        except (OSError, ValueError):
            continue
        if stage in NEXT_STEP:
            b = f"02-reviewed/{status.parent.name}"
            unfinished.append(f"{b} is still '{stage}': {NEXT_STEP[stage].format(b=b)}")
    if not unfinished:
        return

    blocks = int(counter.read_text()) if counter.exists() else 0
    if blocks >= MAX_BLOCKS:
        print(f"stop_check: allowing stop after {blocks} blocks; unfinished: {unfinished}", file=sys.stderr)
        return
    counter.write_text(str(blocks + 1))
    reason = ("You are not done. " + " | ".join(unfinished) +
              " | If you cannot finish, run: python3 _system/scripts/pipeline.py fail \"<bundle>\" --reason \"<why>\"")
    print(json.dumps({"decision": "block", "reason": reason}))


if __name__ == "__main__":
    main()
