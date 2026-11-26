#!/usr/bin/env python3
"""
Optional pipeline guard (G15). Runs before every tool call once switched on.
Agents may only create or edit files INSIDE an item folder in one of the pipeline's work folders.
Everything else (instructions, criteria, templates, spec, README, tests) becomes read-only for agents.

The folder-wide red lines (no deleting, no network, no installs) are already enforced by builder_guard.py.

Switch on: rename .github/hooks/pipeline-guardrails.json.off to pipeline-guardrails.json (a human does this).
Switch off for changes: add .off again. While it is on, the pipeline-builder can't change the pipeline either.
"""
from __future__ import annotations

import json
import sys
from pathlib import Path

# ---- CONFIG: the builder fills this in --------------------------------------------------
WORK_FOLDERS = ["01-inbox", "02-CHANGE-ME", "03-CHANGE-ME", "99-needs-attention"]  # every numbered folder
# ------------------------------------------------------------------------------------------

ROOT = Path(__file__).resolve().parents[2]
WRITE_TOOLS = {"edit", "create", "write", "multiedit", "str_replace", "str_replace_editor", "apply_patch"}


def main() -> None:
    payload = json.loads(sys.stdin.read() or "{}")
    tool = str(payload.get("toolName") or payload.get("tool_name") or "").lower()
    if tool not in WRITE_TOOLS:
        return
    args = payload.get("toolArgs", payload.get("tool_input", {}))
    if isinstance(args, str):
        args = json.loads(args)
    cwd = Path(payload.get("cwd") or ROOT)
    for key in ("path", "file_path", "filePath", "filename"):
        p = args.get(key) if isinstance(args, dict) else None
        if not p:
            continue
        path = Path(p) if Path(p).is_absolute() else cwd / p
        try:
            parts = path.resolve().relative_to(ROOT).parts
        except ValueError:
            parts = ()
        if len(parts) < 3 or parts[0] not in WORK_FOLDERS:
            print(json.dumps({"permissionDecision": "deny", "permissionDecisionReason":
                  f"Editing {p} is not allowed while the pipeline guard is on. Agents may only write inside an item "
                  f"folder in: {', '.join(WORK_FOLDERS)}. To change the pipeline itself, a human switches the guard "
                  "off by renaming .github/hooks/pipeline-guardrails.json to .json.off."}))
            return


if __name__ == "__main__":
    try:
        main()
    except Exception as exc:
        print(json.dumps({"permissionDecision": "deny", "permissionDecisionReason": f"Pipeline guard error: {exc}"}))
