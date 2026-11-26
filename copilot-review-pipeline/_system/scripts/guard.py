#!/usr/bin/env python3
"""
preToolUse hook: runs BEFORE every tool call an agent makes, and can deny it.

What it enforces (rules from .github/copilot-instructions.md, now as code):
  * File edits are only allowed on the one file the current stage may write:
      - REVIEW.md / CHANGELOG.md  while the bundle is in stage 1
      - QUALITY-CHECK.md          while the bundle is in stage 2
    Everything else (decks, status.json, extracted.md, _system/, .github/, other folders) is read-only.
  * Shell commands are limited to an allowlist: pipeline.py, read-only commands, and git without force/mv/rm.
  * No web access (nothing in this workflow needs it, and it closes a data-leak route).

Protocol (GitHub Copilot hooks): JSON on stdin with toolName + toolArgs (camelCase) or
tool_name + tool_input (VS Code style). To deny: print {"permissionDecision": "deny", ...}.
Empty output means "no objection". Note: hook timeouts are fail-open, so keep this fast.

Every decision is logged to review-pipeline-guard.log in the system temp folder. Check it during your first test runs.
"""
from __future__ import annotations

import json
import os
import shlex
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
LOG = Path(tempfile.gettempdir()) / "review-pipeline-guard.log"

WRITE_TOOLS = {"edit", "create", "write", "multiedit", "str_replace", "str_replace_editor", "notebookedit", "apply_patch"}
SHELL_TOOLS = {"bash", "powershell", "shell", "execute", "run_in_terminal"}
WEB_TOOLS = {"web_fetch", "webfetch", "websearch", "web_search", "fetch"}

STAGE_FILES = {
    "stage1-in-progress": {"REVIEW.md", "CHANGELOG.md"},
    "stage2-in-progress": {"QUALITY-CHECK.md"},
}

READ_ONLY_CMDS = {"ls", "cat", "head", "tail", "wc", "grep", "rg", "find", "pwd", "cd", "echo", "sort",
                  "uniq", "diff", "file", "stat", "tree", "true", "date", "which",
                  # PowerShell (Windows) read-only equivalents
                  "dir", "type", "get-content", "gc", "get-childitem", "gci", "select-string", "sls", "test-path",
                  "get-location", "set-location", "write-output", "measure-object", "get-item", "resolve-path"}
GIT_OK = {"status", "diff", "log", "show", "add", "commit", "push", "branch", "rev-parse", "ls-files", "fetch", "pull"}
SEPARATORS = {";", "&&", "||", "|", "&", "\n"}


def out(decision: str | None, reason: str = "", tool: str = "", detail: str = "") -> None:
    try:
        with LOG.open("a", encoding="utf-8") as f:
            f.write(json.dumps({"tool": tool, "decision": decision or "no-objection", "reason": reason, "detail": detail[:300]}) + "\n")
    except OSError:
        pass
    if decision == "deny":
        print(json.dumps({"permissionDecision": "deny", "permissionDecisionReason": reason}))
    sys.exit(0)


def find_paths(args) -> list[str]:
    if isinstance(args, str):
        try:
            args = json.loads(args)
        except json.JSONDecodeError:
            return [args]
    paths = []
    if isinstance(args, dict):
        for key in ("path", "file_path", "filePath", "filename", "target_file", "file"):
            if isinstance(args.get(key), str):
                paths.append(args[key])
        for key in ("paths", "files", "edits"):
            v = args.get(key)
            if isinstance(v, list):
                for item in v:
                    paths += find_paths(item) if isinstance(item, dict) else ([item] if isinstance(item, str) else [])
    return paths


def to_repo_rel(p: str, cwd: str) -> Path | None:
    path = Path(p)
    if not path.is_absolute():
        path = Path(cwd or ROOT) / path
    try:
        return path.resolve().relative_to(ROOT)
    except ValueError:
        return None


def check_write(paths: list[str], cwd: str, tool: str) -> None:
    if not paths:
        out("deny", "Could not determine which file this edit targets. Only REVIEW.md, CHANGELOG.md "
                    "(stage 1) and QUALITY-CHECK.md (stage 2) inside a bundle may be edited.", tool)
    for p in paths:
        r = to_repo_rel(p, cwd)
        if r is None:
            out("deny", f"{p} is outside the repository.", tool, p)
        parts = r.parts
        if len(parts) != 3 or parts[0] != "02-reviewed":
            out("deny", f"Editing {r} is not allowed. Agents may only edit REVIEW.md, CHANGELOG.md or "
                        f"QUALITY-CHECK.md inside a bundle in 02-reviewed/. Files are moved only by pipeline.py.", tool, str(r))
        status = ROOT / parts[0] / parts[1] / "status.json"
        try:
            stage = json.loads(status.read_text(encoding="utf-8"))["stage"]
        except (OSError, ValueError, KeyError):
            out("deny", f"{parts[1]} has no readable status.json. Run pipeline.py start first.", tool, str(r))
        allowed = STAGE_FILES.get(stage, set())
        if parts[2] not in allowed:
            why = ("it is written by pipeline.py and used to check your work" if parts[2] in ("status.json", "extracted.md")
                   else "decks are never edited" if parts[2].lower().endswith((".pptx", ".ppt"))
                   else f"in stage '{stage}' you may only edit: {', '.join(sorted(allowed)) or 'nothing'}")
            out("deny", f"Editing {r} is not allowed: {why}.", tool, str(r))
    out(None, tool=tool, detail=",".join(paths))


def segments(cmd: str) -> list[list[str]]:
    lex = shlex.shlex(cmd, posix=True, punctuation_chars=";&|<>")
    lex.whitespace_split = True
    segs, cur = [], []
    for tok in lex:
        if tok in SEPARATORS:
            if cur:
                segs.append(cur)
            cur = []
        else:
            cur.append(tok)
    if cur:
        segs.append(cur)
    return segs


def check_shell(cmd: str, tool: str) -> None:
    if not cmd.strip():
        out(None, tool=tool)
    if "$(" in cmd or "`" in cmd:
        out("deny", "Command substitution ($(...) or backticks) is not allowed.", tool, cmd)
    try:
        segs = segments(cmd.replace("\\", "/"))  # Windows paths: treat \ as /
    except ValueError:
        out("deny", "Could not parse this command. Use simple commands.", tool, cmd)
    for seg in segs:
        if any(t in (">", ">>", ">|", "<<", "<<<", "<>") or t.startswith((">", "<")) for t in seg):
            out("deny", "Writing files with shell redirection (>, >>) is not allowed. Use the edit tool on the "
                        "file you are allowed to edit, or pipeline.py.", tool, cmd)
        while seg and "=" in seg[0] and not seg[0].startswith("="):
            seg = seg[1:]  # skip VAR=value prefixes
        if not seg:
            continue
        prog = os.path.basename(seg[0].replace("\\", "/")).lower()
        if prog.endswith(".exe"):
            prog = prog[:-4]
        if prog in ("python3", "python", "py"):
            if len(seg) >= 2 and seg[1].replace("\\", "/").endswith("_system/scripts/pipeline.py"):
                continue
            out("deny", "Python may only be used to run _system/scripts/pipeline.py. "
                        "For arithmetic use: python3 _system/scripts/pipeline.py calc \"...\"", tool, cmd)
        if prog == "git":
            sub = next((t for t in seg[1:] if not t.startswith("-")), "")
            if sub in ("mv", "rm", "reset", "checkout", "restore", "clean", "rebase", "stash"):
                out("deny", f"'git {sub}' is not allowed. Only pipeline.py moves files, and history is never rewritten.", tool, cmd)
            if sub == "push" and any(t in ("-f", "--force", "--force-with-lease") or t.startswith("+") for t in seg):
                out("deny", "Force-pushing is not allowed.", tool, cmd)
            if sub not in GIT_OK:
                out("deny", f"'git {sub}' is not on the allowlist ({', '.join(sorted(GIT_OK))}).", tool, cmd)
            continue
        if prog == "find" and any(t in ("-delete", "-exec", "-execdir", "-ok", "-okdir", "-fprint") for t in seg):
            out("deny", "find with -delete/-exec is not allowed.", tool, cmd)
        if prog in READ_ONLY_CMDS:
            continue
        out("deny", f"'{prog}' is not on the allowlist. Allowed: pipeline.py, git (no mv/rm/force), and read-only "
                    f"commands ({', '.join(sorted(READ_ONLY_CMDS))}). Files are moved only by pipeline.py.", tool, cmd)
    out(None, tool=tool, detail=cmd)


def main() -> None:
    try:
        payload = json.loads(sys.stdin.read() or "{}")
    except json.JSONDecodeError:
        out("deny", "Guard could not read the hook payload.")
    tool = str(payload.get("toolName") or payload.get("tool_name") or "").lower()
    args = payload.get("toolArgs", payload.get("tool_input", {}))
    cwd = payload.get("cwd") or str(ROOT)
    if isinstance(args, str):
        try:
            args = json.loads(args)
        except json.JSONDecodeError:
            args = {"command": args}

    if tool in WEB_TOOLS:
        out("deny", "Web access is not needed for this workflow and is disabled.", tool)
    if tool in WRITE_TOOLS:
        check_write(find_paths(args), cwd, tool)
    if tool in SHELL_TOOLS:
        cmd = (args.get("command") or args.get("cmd") or args.get("script") or "") if isinstance(args, dict) else str(args)
        check_shell(str(cmd), tool)
    out(None, tool=tool)  # read/search/commit/other tools: no objection


if __name__ == "__main__":
    try:
        main()
    except SystemExit:
        raise
    except Exception as exc:  # fail closed, but say why
        print(json.dumps({"permissionDecision": "deny", "permissionDecisionReason": f"Guard error: {exc}"}))
        sys.exit(0)
