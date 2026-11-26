#!/usr/bin/env python3
"""
Always-on guard for this folder (preToolUse hook). It applies to EVERY agent here: the pipeline-builder and the
agents it creates. It enforces the folder-wide red lines from _builder/SAFETY.md:

  * nobody edits the builder's own rules: _builder/, the builder agent file, active hook files
    (creating a hook file that ends in .json.off is allowed; switching it on is a human's job)
  * nothing leaves the folder: no web/browser/mail tools, no git push, no network commands
  * no installing or running programs: no pip/npm/npx/brew/winget, no python/node
  * no deleting: rm, del, Remove-Item, ... are blocked (move items to 99-needs-attention instead)
  * file moves and copies only inside this folder

Protocol: JSON on stdin (toolName/toolArgs or tool_name/tool_input). To refuse, print
{"permissionDecision": "deny", "permissionDecisionReason": "..."}; no output = no objection.
Decisions are logged to builder-guard.log in the system temp folder.
"""
from __future__ import annotations

import json
import os
import re
import shlex
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
LOG = Path(tempfile.gettempdir()) / "builder-guard.log"

WRITE_TOOLS = {"edit", "create", "write", "multiedit", "str_replace", "str_replace_editor", "apply_patch", "notebookedit"}
SHELL_TOOLS = {"bash", "powershell", "shell", "execute", "run_in_terminal"}
OUTSIDE_TOOL = re.compile(r"web|fetch|http|browser|playwright|puppeteer|mail|slack|teams|outlook|gmail|calendar|drive")

READ_ONLY = {"ls", "cat", "head", "tail", "wc", "grep", "rg", "find", "pwd", "cd", "echo", "sort", "uniq", "diff",
             "file", "stat", "tree", "true", "date", "which", "dir", "type", "get-content", "gc", "get-childitem",
             "gci", "select-string", "sls", "test-path", "get-location", "set-location", "write-output", "get-item",
             "resolve-path", "measure-object", "get-date"}
MAKE = {"mkdir", "md", "touch", "new-item", "ni"}
MOVE = {"mv", "cp", "move", "copy", "move-item", "copy-item", "mi", "cpi", "rename-item", "ren"}
DELETE = {"rm", "rmdir", "del", "erase", "rd", "remove-item", "ri", "unlink", "shred", "trash"}
NETWORK_OR_INSTALL = {"curl", "wget", "pip", "pip3", "npm", "npx", "pnpm", "yarn", "brew", "winget", "choco", "apt",
                      "apt-get", "ssh", "scp", "rsync", "ftp", "invoke-webrequest", "iwr", "invoke-restmethod",
                      "irm", "start-process", "open", "start", "xdg-open", "osascript"}
INTERPRETERS = {"python", "python3", "py", "node", "deno", "bun", "ruby", "perl", "php", "bash", "sh", "zsh",
                "pwsh", "powershell", "cmd"}
GIT_OK = {"status", "diff", "log", "show", "add", "commit", "branch", "rev-parse", "ls-files", "init"}
SEPARATORS = {";", "&&", "||", "|", "&"}


def out(decision, reason="", tool="", detail=""):
    try:
        with LOG.open("a", encoding="utf-8") as f:
            f.write(json.dumps({"tool": tool, "decision": decision or "no-objection", "reason": reason,
                                "detail": str(detail)[:300]}) + "\n")
    except OSError:
        pass
    if decision == "deny":
        print(json.dumps({"permissionDecision": "deny", "permissionDecisionReason": reason}))
    sys.exit(0)


def rel(p: str, cwd: str) -> Path | None:
    path = Path(p.replace("\\", "/")).expanduser()
    if not path.is_absolute():
        path = Path(cwd or ROOT) / path
    try:
        return path.resolve().relative_to(ROOT)
    except ValueError:
        return None


def protected(r: Path, creating: bool = True) -> str | None:
    s = r.as_posix()
    if s == "_builder" or s.startswith("_builder/"):
        return "_builder/ holds the builder's own rules and is read-only for agents."
    if s == ".github/agents/pipeline-builder.agent.md":
        return "The pipeline-builder's own instructions are read-only for agents."
    if s.startswith(".github/hooks/") and not s.endswith(".json.off"):
        return ("Active hook files can only be changed by a human. Agents may only create hook files ending in "
                "'.json.off' (switched off).")
    return None


def paths_from(args) -> list[str]:
    if isinstance(args, str):
        try:
            args = json.loads(args)
        except json.JSONDecodeError:
            return [args]
    found = []
    if isinstance(args, dict):
        for k in ("path", "file_path", "filePath", "filename", "target_file", "file", "new_path", "old_path"):
            if isinstance(args.get(k), str):
                found.append(args[k])
        for k in ("paths", "files", "edits"):
            if isinstance(args.get(k), list):
                for it in args[k]:
                    found += paths_from(it) if isinstance(it, dict) else ([it] if isinstance(it, str) else [])
    return found


def check_write(args, cwd, tool):
    paths = paths_from(args)
    if not paths:
        out("deny", "Could not tell which file this edit targets.", tool)
    for p in paths:
        r = rel(p, cwd)
        if r is None:
            out("deny", f"{p} is outside this folder. Agents only work inside the pipeline folder.", tool, p)
        why = protected(r)
        if why:
            out("deny", f"Editing {r} is not allowed: {why}", tool, p)
    out(None, tool=tool, detail=paths)


def segments(cmd: str):
    lex = shlex.shlex(cmd.replace("\\", "/"), posix=True, punctuation_chars=";&|<>")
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


def check_shell(cmd: str, cwd: str, tool: str):
    if "$(" in cmd or "`" in cmd:
        out("deny", "Command substitution is not allowed. Use simple commands.", tool, cmd)
    try:
        segs = segments(cmd)
    except ValueError:
        out("deny", "Could not read this command. Use simple commands.", tool, cmd)
    for seg in segs:
        if any(t.startswith((">", "<")) for t in seg):
            out("deny", "Writing with > or >> is not allowed. Use the edit tool to write files.", tool, cmd)
        while seg and "=" in seg[0] and not seg[0].startswith("-"):
            seg = seg[1:]
        if not seg:
            continue
        prog = os.path.basename(seg[0]).lower()
        prog = prog[:-4] if prog.endswith(".exe") else prog
        if prog in NETWORK_OR_INSTALL:
            out("deny", f"'{prog}' is not allowed: agents don't install software, open programs or use the network. "
                        "Ask the human to do it, if it is really needed.", tool, cmd)
        if prog in INTERPRETERS:
            out("deny", f"Running '{prog}' is not allowed in this folder. Pipelines here work with files only.", tool, cmd)
        if prog in DELETE:
            out("deny", "Deleting is not allowed. Move the item to 99-needs-attention/ instead, or ask the human.", tool, cmd)
        if prog == "git":
            sub = next((t for t in seg[1:] if not t.startswith("-")), "")
            if sub not in GIT_OK:
                out("deny", f"'git {sub}' is not allowed (nothing leaves this folder; history is never rewritten).", tool, cmd)
            continue
        if prog == "find" and any(t in ("-delete", "-exec", "-execdir", "-ok") for t in seg):
            out("deny", "find with -delete or -exec is not allowed.", tool, cmd)
        if prog in MOVE or prog in MAKE:
            targets = [t for t in seg[1:] if not t.startswith("-")]
            copying = prog in ("cp", "copy", "copy-item", "cpi")
            for i, t in enumerate(targets):
                r = rel(t, cwd)
                if r is None:
                    out("deny", f"'{t}' is outside this folder. Moves and copies stay inside the pipeline folder.", tool, cmd)
                is_source = copying and i < len(targets) - 1   # copying FROM _builder/ is fine
                why = None if is_source else protected(r)
                if why:
                    out("deny", f"'{t}': {why}", tool, cmd)
            continue
        if prog in READ_ONLY:
            continue
        out("deny", f"'{prog}' is not on the list of allowed commands. Allowed: reading/listing files, making folders, "
                    "moving or copying inside this folder, and git without push.", tool, cmd)
    out(None, tool=tool, detail=cmd)


def main():
    try:
        payload = json.loads(sys.stdin.read() or "{}")
    except json.JSONDecodeError:
        out("deny", "Guard could not read the hook input.")
    tool = str(payload.get("toolName") or payload.get("tool_name") or "").lower()
    args = payload.get("toolArgs", payload.get("tool_input", {}))
    cwd = payload.get("cwd") or str(ROOT)
    if isinstance(args, str):
        try:
            args = json.loads(args)
        except json.JSONDecodeError:
            args = {"command": args}
    if tool in WRITE_TOOLS:
        check_write(args, cwd, tool)
    if tool in SHELL_TOOLS:
        cmd = (args.get("command") or args.get("cmd") or args.get("script") or "") if isinstance(args, dict) else str(args)
        check_shell(str(cmd), cwd, tool)
    if OUTSIDE_TOOL.search(tool):
        out("deny", f"'{tool}' reaches outside this folder (web, browser, mail or other apps). Not allowed in these "
                    "pipelines without trainer or IT approval. See _builder/SAFETY.md, risk level R3.", tool)
    out(None, tool=tool)


if __name__ == "__main__":
    try:
        main()
    except SystemExit:
        raise
    except Exception as exc:
        print(json.dumps({"permissionDecision": "deny", "permissionDecisionReason": f"Guard error: {exc}"}))
        sys.exit(0)
