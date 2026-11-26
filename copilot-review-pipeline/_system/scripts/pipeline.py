#!/usr/bin/env python3
"""
Review pipeline: the ONLY thing that moves files between folders.

The agents do the thinking (reviewing, judging). This script does everything that
must be identical every time: creating bundles, extracting slide text, moving
folders, checking structure, and recording an audit trail in status.json.

Commands
  next --stage 1|2           What should this stage work on? Prints NEXT: <path> or NOTHING
  start <inbox-file>         Stage 1: create bundle, move deck, extract text, copy templates
  complete-stage1 <bundle>   Stage 1: check REVIEW.md + CHANGELOG.md, then hand over to stage 2
  begin-stage2 <bundle>      Stage 2: lock stage-1 files, create QUALITY-CHECK.md
  complete-stage2 <bundle>   Stage 2: check QUALITY-CHECK.md, move to ready-for-human or needs-attention
  fail <bundle> --reason ..  Escape hatch: move bundle to 99-needs-attention
  check <bundle>             Run the checks for the bundle's current stage without changing anything
  calc "<expression>"        Calculator for agents (agents should not do arithmetic in their heads)
  status                     Overview of all bundles (for humans)
  doctor                     Is this computer ready? (Python version, python-pptx, folders, worktree warning)
  repair <folder>            Put the deck from a half-made bundle (no status.json) back in 01-inbox

Only the Python standard library is needed, except `start`, which needs python-pptx.
"""
from __future__ import annotations

import argparse
import ast
import datetime as dt
import hashlib
import json
import operator
import re
import shutil
import sys
import unicodedata
from pathlib import Path

PIPELINE_VERSION = "1.0"
ROOT = Path(__file__).resolve().parents[2]
INBOX = ROOT / "01-inbox"
REVIEWED = ROOT / "02-reviewed"
READY = ROOT / "03-ready-for-human"
ATTENTION = ROOT / "99-needs-attention"
SYSTEM = ROOT / "_system"
TEMPLATES = SYSTEM / "templates"
CRITERIA_FILE = SYSTEM / "REVIEW-CRITERIA.md"

MAX_ATTEMPTS = 3
MAX_ROWS = 20
MAX_LOW = 5
MAX_EDITS = 10
ACTIONS = {"Edit", "Suggestion"}
EDIT_CRITERIA = {"C2", "C5"}

DOC_TYPES = {"report", "proposal", "data-analysis", "advice", "other"}
VERDICTS = {"Ready", "Minor changes", "Major changes"}
RESULTS = {"Pass", "Partial", "Fail"}
CRITERIA = [f"C{i}" for i in range(1, 9)]
SEVERITIES = ["High", "Medium", "Low"]
QUESTIONS = [f"Q{i}" for i in range(1, 10)]
NO_QUOTE = {"—", "-", "–", "n/a", "N/A", ""}

STAGE1 = "stage1-in-progress"
AWAITING2 = "awaiting-stage2"
STAGE2 = "stage2-in-progress"
DONE_READY = "ready-for-human"
DONE_ATTENTION = "needs-attention"


# ----------------------------------------------------------------- helpers

def now() -> str:
    return dt.datetime.now(dt.timezone.utc).replace(microsecond=0).isoformat()


def sha256(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def rel(path: Path) -> str:
    try:
        return str(path.resolve().relative_to(ROOT))
    except ValueError:
        return str(path)


def die(msg: str, code: int = 1) -> None:
    print(f"ERROR: {msg}")
    sys.exit(code)


def resolve(p: str) -> Path:
    path = Path(p)
    if not path.is_absolute():
        path = ROOT / path
    return path.resolve()


def load_status(bundle: Path) -> dict:
    f = bundle / "status.json"
    if not f.exists():
        die(f"{rel(bundle)} has no status.json. Is this a bundle folder?")
    return json.loads(f.read_text(encoding="utf-8"))


def save_status(bundle: Path, st: dict) -> None:
    (bundle / "status.json").write_text(json.dumps(st, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")


def log(st: dict, event: str, detail: str = "") -> None:
    st.setdefault("history", []).append({"at": now(), "event": event, "detail": detail})


def slugify(name: str) -> str:
    s = unicodedata.normalize("NFKD", name).encode("ascii", "ignore").decode()
    s = re.sub(r"[^a-zA-Z0-9]+", "-", s).strip("-").lower()
    return s[:60] or "deck"


def normalise(text: str) -> str:
    """Normalise text so quotes match regardless of curly quotes, dashes, case and spacing."""
    t = unicodedata.normalize("NFKC", text)
    for a, b in {"“": '"', "”": '"', "„": '"', "‘": "'", "’": "'", "–": "-", "—": "-", "…": "...", "|": "/"}.items():
        t = t.replace(a, b)
    t = t.replace("**", "").replace("`", "")
    return re.sub(r"\s+", " ", t).strip().lower()


def bundles(folder: Path) -> list[Path]:
    return sorted(p for p in folder.iterdir() if p.is_dir() and (p / "status.json").exists()) if folder.exists() else []


def move_bundle(bundle: Path, dest_root: Path) -> Path:
    dest_root.mkdir(exist_ok=True)
    dest = dest_root / bundle.name
    if dest.exists():
        dest = dest_root / f"{bundle.name}-{dt.datetime.now().strftime('%H%M%S')}"
    shutil.move(str(bundle), str(dest))
    return dest


def fill(template: str, values: dict) -> str:
    for k, v in values.items():
        template = template.replace("{{" + k + "}}", str(v))
    return template


# ----------------------------------------------------------------- environment checks

INSTALL_HINT = ("A human must install it ONCE, outside Copilot, in a normal terminal:\n"
                "    {py} -m pip install python-pptx\n"
                "If that says 'externally-managed-environment' (common on Mac), use:\n"
                "    {py} -m pip install --user --break-system-packages python-pptx\n"
                "Agents: do not try to install it yourself (the guard blocks pip on purpose). Stop and tell the human.")


def pptx_available() -> bool:
    try:
        import pptx  # noqa: F401
        return True
    except ImportError:
        return False


def broken_bundles() -> list[Path]:
    """Folders in 02-reviewed without status.json: left behind by an older pipeline version or a crash."""
    return sorted(p for p in REVIEWED.iterdir() if p.is_dir() and not (p / "status.json").exists()) if REVIEWED.exists() else []


def cmd_doctor(args) -> None:
    problems = []
    print(f"Python: {sys.version.split()[0]} at {sys.executable}")
    if sys.version_info < (3, 10):
        problems.append("Python 3.10 or newer is needed.")
    if pptx_available():
        import pptx
        print(f"python-pptx: OK ({pptx.__version__})")
    else:
        problems.append("python-pptx is NOT installed for this Python.\n" + INSTALL_HINT.format(py=sys.executable))
    for folder in (INBOX, REVIEWED, READY, ATTENTION, TEMPLATES):
        if not folder.exists():
            problems.append(f"Folder {rel(folder)} is missing.")
    for b in broken_bundles():
        problems.append(f"{rel(b)} is a half-made bundle (no status.json). Fix it with: "
                        f"python3 _system/scripts/pipeline.py repair \"{rel(b)}\"")
    if "copilot-worktrees" in str(ROOT) or "/worktrees/" in str(ROOT):
        print(f"WARNING: this session runs in a worktree ({ROOT}).\n"
              "  Results will NOT appear in the manager's own folder. Start the session with 'Local repository' instead.")
    if problems:
        print("\nNOT READY:")
        for pr in problems:
            print(f"  - {pr}")
        sys.exit(1)
    print("READY: the pipeline can run.")


def cmd_repair(args) -> None:
    folder = resolve(args.bundle)
    if folder.parent != REVIEWED.resolve() or not folder.is_dir():
        die(f"{args.bundle} is not a folder in 02-reviewed/.")
    if (folder / "status.json").exists():
        die("This bundle has a status.json, so it is not broken. Use 'fail' to escalate it instead.")
    INBOX.mkdir(exist_ok=True)
    moved = []
    for f in sorted(folder.iterdir()):
        if f.is_file() and f.suffix.lower() in (".pptx", ".ppt"):
            dest = INBOX / f.name
            if dest.exists():
                die(f"01-inbox/{f.name} already exists. A human must sort this out.")
            shutil.move(str(f), str(dest))
            moved.append(f.name)
    leftovers = list(folder.iterdir())
    if leftovers:
        die(f"Moved {moved} back to 01-inbox/, but other files remain in {rel(folder)}: "
            f"{[p.name for p in leftovers]}. A human must check them.")
    folder.rmdir()
    print(f"REPAIRED: moved {moved} back to 01-inbox/ and removed the empty folder {rel(folder)}.")


# ----------------------------------------------------------------- extraction

def extract_pptx(path: Path) -> tuple[str, list[dict]]:
    try:
        from pptx import Presentation
        from pptx.enum.shapes import MSO_SHAPE_TYPE
    except ImportError:
        die("python-pptx is not installed. Run: pip install -r _system/scripts/requirements.txt")

    prs = Presentation(str(path))
    slides = []

    def walk(shapes, out):
        for shape in shapes:
            try:
                if shape.shape_type == MSO_SHAPE_TYPE.GROUP:
                    walk(shape.shapes, out)
                    continue
                if getattr(shape, "has_table", False) and shape.has_table:
                    rows = []
                    for r in shape.table.rows:
                        rows.append("| " + " | ".join(c.text.replace("\n", " ").strip() for c in r.cells) + " |")
                    if rows:
                        cols = rows[0].count("|") - 1
                        rows.insert(1, "|" + "---|" * cols)
                        out.append("**Table:**\n\n" + "\n".join(rows))
                    continue
                if getattr(shape, "has_chart", False) and shape.has_chart:
                    ch = shape.chart
                    lines = [f"**Chart ({str(ch.chart_type).split('.')[-1].split(' ')[0].lower()}):**"]
                    if ch.has_title and ch.chart_title.has_text_frame:
                        lines.append(f"Chart title: {ch.chart_title.text_frame.text}")
                    for plot in ch.plots:
                        cats = [str(c) for c in plot.categories]
                        for s in plot.series:
                            vals = list(s.values)
                            pairs = ", ".join(f"{c} = {v}" for c, v in zip(cats, vals)) if cats else ", ".join(map(str, vals))
                            lines.append(f"- Series \"{s.name}\": {pairs}")
                    out.append("\n".join(lines))
                    continue
                if shape.shape_type == MSO_SHAPE_TYPE.PICTURE:
                    out.append(f"**Image:** \"{shape.name}\" (content of images cannot be read or checked)")
                    continue
                if getattr(shape, "has_text_frame", False) and shape.has_text_frame:
                    text = "\n".join(p.text for p in shape.text_frame.paragraphs if p.text.strip())
                    if text.strip():
                        out.append(text)
            except Exception as exc:  # never let one odd shape break extraction
                out.append(f"**Unreadable element:** {shape.name} ({exc.__class__.__name__})")

    for i, slide in enumerate(prs.slides, start=1):
        title_shape = slide.shapes.title
        title = title_shape.text.strip().replace("\n", " ") if title_shape is not None and title_shape.has_text_frame else ""
        body: list[str] = []
        walk([s for s in slide.shapes if title_shape is None or s.shape_id != title_shape.shape_id], body)
        notes = ""
        if slide.has_notes_slide:
            notes = slide.notes_slide.notes_text_frame.text.strip()
        hidden = slide._element.get("show") == "0"
        slides.append({"number": i, "title": title, "body": body, "notes": notes, "hidden": hidden})

    md = [f"# Extracted content: {path.name}", "",
          "Generated by pipeline.py. Do not edit. Slide numbers match the deck. "
          "Quote from this file exactly.", ""]
    for s in slides:
        md.append(f"## Slide {s['number']}: {s['title'] or '(no title)'}")
        if s["hidden"]:
            md.append("\n**Note:** this slide is HIDDEN in the deck.")
        md.append("")
        md.extend(b + "\n" for b in s["body"]) if s["body"] else md.append("(no body text)\n")
        if s["notes"]:
            md.append("**Speaker notes:**\n\n" + s["notes"] + "\n")
    return "\n".join(md).rstrip() + "\n", slides


# ----------------------------------------------------------------- parsing helpers

def table_rows(text: str, first_col: str) -> list[list[str]]:
    """Return data rows of the first markdown table whose header starts with `first_col`."""
    lines = text.splitlines()
    for i, line in enumerate(lines):
        s = line.strip()
        if s.startswith("|") and s.strip("|").split("|")[0].strip() == first_col:
            rows = []
            for row in lines[i + 1:]:
                r = row.strip()
                if not r.startswith("|"):
                    break
                if re.match(r"^\|\s*:?-{3,}", r):
                    continue
                rows.append([c.strip() for c in r.strip("|").split("|")])
            return rows
    return []


def field(text: str, label: str) -> str | None:
    m = re.search(r"\*\*" + re.escape(label) + r":\*\*\s*(.+)", text)
    return m.group(1).strip() if m else None


def section(text: str, heading: str) -> str | None:
    m = re.search(r"^## " + re.escape(heading) + r"\s*$(.*?)(?=^## |\Z)", text, re.M | re.S)
    return m.group(1).strip() if m else None


def check_blockquotes(text: str, corpus: str, filename: str) -> list[str]:
    errs = []
    for line in text.splitlines():
        if line.startswith(">"):
            q = line.lstrip("> ").strip().strip('"“”')
            if q and normalise(q) not in corpus:
                errs.append(f"{filename}: quoted line not found in extracted.md: \"{q[:80]}\". Quote exactly or remove the '>'.")
    return errs


# ----------------------------------------------------------------- edits

def check_edit(rid: str, crit: str, current: str, new: str) -> list[str]:
    """Rules that make an Edit 'wording only'. Deterministic: the agent cannot argue with these."""
    errs = []
    if crit not in EDIT_CRITERIA:
        errs.append(f"CHANGELOG.md {rid}: Edits are only allowed for C2 and C5 (wording). Make this a Suggestion.")
    if current in NO_QUOTE:
        errs.append(f"CHANGELOG.md {rid}: an Edit needs the exact current text. Adding missing content is a Suggestion.")
    if not new.strip():
        errs.append(f"CHANGELOG.md {rid}: an Edit needs the exact new text.")
    if new.strip() == current.strip():
        errs.append(f"CHANGELOG.md {rid}: new text is identical to the current text.")
    old_nums, new_nums = re.findall(r"\d+", current), re.findall(r"\d+", new)
    if sorted(old_nums) != sorted(new_nums):
        errs.append(f"CHANGELOG.md {rid}: this Edit changes numbers ({old_nums} -> {new_nums}). "
                    "Numbers are never edited. Make it a Suggestion.")
    if len(new) > 2 * len(current) + 60:
        errs.append(f"CHANGELOG.md {rid}: new text is much longer than the original. An Edit rewords; it does not add content.")
    return errs


def _paragraphs(shapes):
    from pptx.enum.shapes import MSO_SHAPE_TYPE
    for shape in shapes:
        if shape.shape_type == MSO_SHAPE_TYPE.GROUP:
            yield from _paragraphs(shape.shapes)
        elif getattr(shape, "has_table", False) and shape.has_table:
            for row in shape.table.rows:
                for cell in row.cells:
                    yield from cell.text_frame.paragraphs
        elif getattr(shape, "has_text_frame", False) and shape.has_text_frame:
            yield from shape.text_frame.paragraphs


def apply_edits(original: Path, revised: Path, edits: list[dict]) -> list[str]:
    """Apply Edit rows to a COPY of the deck, keeping formatting where possible. Returns errors."""
    from pptx import Presentation
    prs = Presentation(str(original))
    slides = list(prs.slides)
    errs = []
    for e in edits:
        paras = list(_paragraphs(slides[int(e["slide"]) - 1].shapes))
        hits = [p for p in paras if e["current"] in "".join(r.text for r in p.runs)]
        count = sum("".join(r.text for r in p.runs).count(e["current"]) for p in hits)
        if count == 0:
            errs.append(f"CHANGELOG.md {e['id']}: the current text was not found on slide {e['slide']} "
                        "(it must match one paragraph exactly; check the slide number and copy it character for character).")
            continue
        if count > 1:
            errs.append(f"CHANGELOG.md {e['id']}: the current text appears {count} times on slide {e['slide']}. "
                        "Quote a longer, unique piece of text.")
            continue
        p = hits[0]
        runs = list(p.runs)
        full = "".join(r.text for r in runs)
        start = full.index(e["current"])
        pos = 0
        for r in runs:  # if the text sits inside one run, replace there and keep its formatting
            if pos <= start and start + len(e["current"]) <= pos + len(r.text):
                r.text = r.text.replace(e["current"], e["new"], 1)
                break
            pos += len(r.text)
        else:  # spans several runs: put the new paragraph text in the first run
            runs[0].text = full.replace(e["current"], e["new"], 1)
            for r in runs[1:]:
                r.text = ""
    if not errs:
        prs.save(str(revised))
    return errs


# ----------------------------------------------------------------- checks

def check_stage1(bundle: Path, st: dict) -> tuple[list[str], dict]:
    errs: list[str] = []
    info: dict = {}
    n = st["slide_count"]
    corpus = normalise((bundle / "extracted.md").read_text(encoding="utf-8"))
    review = (bundle / "REVIEW.md").read_text(encoding="utf-8")
    changelog = (bundle / "CHANGELOG.md").read_text(encoding="utf-8")

    # --- REVIEW.md structure
    for name, text in (("REVIEW.md", review), ("CHANGELOG.md", changelog)):
        left = len(re.findall(r"\{\{", text))
        if left:
            errs.append(f"{name}: {left} unfilled {{{{...}}}} marker(s) remain. Replace every marker.")
    for h in ("Summary for the author", "Results per criterion", "Slide by slide", "Things I could not check"):
        body = section(review, h)
        if body is None:
            errs.append(f"REVIEW.md: heading '## {h}' is missing. Keep the template headings.")
        elif not body.strip():
            errs.append(f"REVIEW.md: section '## {h}' is empty.")
    summary = section(review, "Summary for the author") or ""
    if len(summary.split()) < 25:
        errs.append("REVIEW.md: the summary is too short (fewer than 25 words). Write 3 to 5 sentences.")

    doc_type = field(review, "Document type")
    if doc_type not in DOC_TYPES:
        errs.append(f"REVIEW.md: 'Document type' must be one of {sorted(DOC_TYPES)}, found: {doc_type!r}")
    verdict = field(review, "Overall verdict")
    if verdict not in VERDICTS:
        errs.append(f"REVIEW.md: 'Overall verdict' must be one of {sorted(VERDICTS)}, found: {verdict!r}")

    results = {}
    for row in table_rows(review, "ID"):
        if row and row[0] in CRITERIA:
            results[row[0]] = row[2] if len(row) > 2 else ""
    for c in CRITERIA:
        if c not in results:
            errs.append(f"REVIEW.md: criterion {c} is missing from the results table.")
        elif results[c] not in RESULTS:
            errs.append(f"REVIEW.md: result for {c} must be Pass, Partial or Fail, found: {results[c]!r}")

    slide_part = section(review, "Slide by slide") or ""
    for i in range(1, n + 1):
        m = re.search(r"^### Slide " + str(i) + r"\b.*?$(.*?)(?=^### Slide |\Z)", slide_part, re.M | re.S)
        if not m:
            errs.append(f"REVIEW.md: section '### Slide {i}' is missing. Every slide needs a section.")
        elif not m.group(1).strip():
            errs.append(f"REVIEW.md: section '### Slide {i}' is empty. Write findings or 'No issues.'")
    extra = [int(x) for x in re.findall(r"^### Slide (\d+)", slide_part, re.M) if int(x) > n]
    if extra:
        errs.append(f"REVIEW.md: the deck has {n} slides but you wrote sections for slide(s) {extra}.")
    errs += check_blockquotes(review, corpus, "REVIEW.md")

    # --- CHANGELOG.md rows
    rows = table_rows(changelog, "ID")
    entries = []
    no_changes = False
    for idx, row in enumerate(rows, start=1):
        if len(row) != 8:
            errs.append(f"CHANGELOG.md row {idx}: expected 8 columns, found {len(row)}. Replace any | inside text with /.")
            continue
        rid, slide, crit, sev, action, quote, change, why = row
        if rid in NO_QUOTE and "no changes proposed" in change.lower():
            no_changes = True
            continue
        if not re.fullmatch(r"P\d{2}", rid):
            errs.append(f"CHANGELOG.md row {idx}: ID must look like P01, found {rid!r}")
        if not slide.isdigit() or not 1 <= int(slide) <= n:
            errs.append(f"CHANGELOG.md {rid}: slide must be a number from 1 to {n}, found {slide!r}")
        if crit not in CRITERIA:
            errs.append(f"CHANGELOG.md {rid}: criterion must be C1 to C8, found {crit!r}")
        if sev not in SEVERITIES:
            errs.append(f"CHANGELOG.md {rid}: severity must be High, Medium or Low, found {sev!r}")
        if action not in ACTIONS:
            errs.append(f"CHANGELOG.md {rid}: Action must be Edit or Suggestion, found {action!r}")
        q = quote.strip()
        if action != "Edit":
            q = q.strip('"“”')
        if q not in NO_QUOTE and normalise(q) not in corpus:
            errs.append(f"CHANGELOG.md {rid}: quote not found in extracted.md: \"{q[:80]}\". Copy it exactly, or use — if pointing at something missing.")
        if action == "Edit":
            errs += check_edit(rid, crit, q, change)
        elif len(change.split()) < 4:
            errs.append(f"CHANGELOG.md {rid}: the proposed change is too vague. Say concretely what to change.")
        if len(why.split()) < 3:
            errs.append(f"CHANGELOG.md {rid}: 'Why' is missing or too short.")
        entries.append({"id": rid, "slide": slide, "criterion": crit, "severity": sev, "action": action,
                        "current": q, "new": change})

    if not entries and not no_changes:
        errs.append("CHANGELOG.md: no rows found. Add rows, or the single 'No changes proposed' row.")
    if entries and no_changes:
        errs.append("CHANGELOG.md: has both changes and a 'No changes proposed' row. Remove the latter.")
    ids = [e["id"] for e in entries]
    if ids != [f"P{i:02d}" for i in range(1, len(ids) + 1)]:
        errs.append(f"CHANGELOG.md: IDs must be numbered P01, P02, ... in order. Found {ids}")
    edits = [e for e in entries if e["action"] == "Edit"]
    if len(edits) > MAX_EDITS:
        errs.append(f"CHANGELOG.md: {len(edits)} Edits, max is {MAX_EDITS}. Turn the least important into Suggestions.")
    if len(entries) > MAX_ROWS:
        errs.append(f"CHANGELOG.md: {len(entries)} rows, max is {MAX_ROWS}. Keep the most severe.")
    lows = sum(e["severity"] == "Low" for e in entries)
    if lows > MAX_LOW:
        errs.append(f"CHANGELOG.md: {lows} Low rows, max is {MAX_LOW}.")
    order = [SEVERITIES.index(e["severity"]) for e in entries if e["severity"] in SEVERITIES]
    if order != sorted(order):
        errs.append("CHANGELOG.md: rows must be ordered High, then Medium, then Low.")

    # --- consistency between verdict, criteria table and changelog
    highs = sum(e["severity"] == "High" for e in entries)
    mediums = sum(e["severity"] == "Medium" for e in entries)
    expected = "Major changes" if highs else ("Minor changes" if mediums > 3 else "Ready")
    if verdict in VERDICTS and verdict != expected:
        errs.append(f"REVIEW.md: verdict is '{verdict}' but the verdict rule gives '{expected}' "
                    f"({highs} High, {mediums} Medium). Fix the verdict or the severities.")
    for c in CRITERIA:
        res = results.get(c)
        rows_c = [e for e in entries if e["criterion"] == c]
        if res == "Pass" and any(e["severity"] in ("High", "Medium") for e in rows_c):
            errs.append(f"REVIEW.md: {c} is 'Pass' but the changelog has High/Medium findings for {c}.")
        if res in ("Partial", "Fail") and not rows_c:
            errs.append(f"REVIEW.md: {c} is '{res}' but the changelog has no finding for {c}. Add one or change the result.")

    info.update(document_type=doc_type, verdict=verdict, high=highs, medium=mediums, low=lows,
                changes=len(entries), edits=len(edits))
    info["_edits"] = edits
    return errs, info


def check_stage2(bundle: Path, st: dict) -> tuple[list[str], dict]:
    errs: list[str] = []
    qc_file = bundle / "QUALITY-CHECK.md"
    if not qc_file.exists():
        return ["QUALITY-CHECK.md is missing. Run begin-stage2 first."], {}
    qc = qc_file.read_text(encoding="utf-8")
    corpus = normalise((bundle / "extracted.md").read_text(encoding="utf-8"))

    for name, expected in st.get("fingerprints", {}).items():
        f = bundle / name
        if not f.exists() or sha256(f) != expected:
            errs.append(f"{name} was changed or removed after stage 1. Stage 2 must not edit it.")

    left = len(re.findall(r"\{\{", qc))
    if left:
        errs.append(f"QUALITY-CHECK.md: {left} unfilled {{{{...}}}} marker(s) remain.")
    for h in ("Checklist", "Missed or incorrect findings", "Notes for the human reviewer"):
        body = section(qc, h)
        if body is None:
            errs.append(f"QUALITY-CHECK.md: heading '## {h}' is missing.")
        elif not body.strip():
            errs.append(f"QUALITY-CHECK.md: section '## {h}' is empty.")

    verdict = field(qc, "Verdict")
    if verdict not in ("PASS", "FAIL"):
        errs.append(f"QUALITY-CHECK.md: Verdict must be PASS or FAIL, found {verdict!r}")
    answers = {}
    for row in table_rows(qc, "#"):
        if row and row[0] in QUESTIONS:
            answers[row[0]] = (row[2] if len(row) > 2 else "", row[3] if len(row) > 3 else "")
    for q in QUESTIONS:
        if q not in answers:
            errs.append(f"QUALITY-CHECK.md: {q} is missing from the checklist.")
        elif answers[q][0] not in ("Yes", "No"):
            errs.append(f"QUALITY-CHECK.md: {q} must be answered Yes or No, found {answers[q][0]!r}")
        elif not answers[q][1].strip():
            errs.append(f"QUALITY-CHECK.md: {q} needs a one-line note.")
    nos = [q for q, (a, _) in answers.items() if a == "No"]
    if verdict == "PASS" and nos:
        errs.append(f"QUALITY-CHECK.md: verdict is PASS but {nos} answered No. PASS requires all Yes.")
    if verdict == "FAIL" and not nos and len(answers) == len(QUESTIONS):
        errs.append("QUALITY-CHECK.md: verdict is FAIL but every answer is Yes. Answer honestly or change the verdict.")
    errs += check_blockquotes(qc, corpus, "QUALITY-CHECK.md")
    return errs, {"qc_verdict": verdict, "qc_no": nos}


# ----------------------------------------------------------------- commands

def cmd_next(args) -> None:
    broken = broken_bundles()
    if broken:
        print(f"BROKEN: {rel(broken[0])}")
        print("This folder has no status.json (an earlier run crashed). Repair it first with:\n"
              f"    python3 _system/scripts/pipeline.py repair \"{rel(broken[0])}\"\n"
              "Then run 'next' again.")
        return
    if args.stage == 1 and not pptx_available():
        print("BLOCKED: python-pptx is not installed.\n" + INSTALL_HINT.format(py=sys.executable))
        return
    if args.stage == 1:
        busy = [b for b in bundles(REVIEWED) if load_status(b)["stage"] == STAGE1]
        if busy:
            print(f"RESUME: {rel(busy[0])}")
            print("A bundle is already in stage 1 (a previous session stopped early). "
                  "Skip 'start' and continue from step 3 of your procedure with this bundle.")
            return
        items = sorted(p for p in INBOX.iterdir() if p.is_file() and not p.name.startswith(".")) if INBOX.exists() else []
        if not items:
            print("NOTHING: the inbox is empty. Stop.")
            return
        print(f"NEXT: {rel(items[0])}")
        if len(items) > 1:
            print(f"({len(items) - 1} more waiting. Process only this one in this session.)")
    else:
        busy = [b for b in bundles(REVIEWED) if load_status(b)["stage"] == STAGE2]
        if busy:
            print(f"RESUME: {rel(busy[0])}")
            print("This bundle is already in stage 2. Skip 'begin-stage2' and continue from step 3.")
            return
        waiting = [b for b in bundles(REVIEWED) if load_status(b)["stage"] == AWAITING2]
        if not waiting:
            print("NOTHING: no bundle is waiting for the quality check. Stop.")
            return
        print(f"NEXT: {rel(waiting[0])}")


def cmd_start(args) -> None:
    src = resolve(args.file)
    if not src.exists() or src.parent != INBOX.resolve():
        die(f"{args.file} is not a file in 01-inbox/.")
    if src.suffix.lower() == ".pptx" and not pptx_available():
        die("python-pptx is not installed, so the deck cannot be read. Nothing was moved.\n"
            + INSTALL_HINT.format(py=sys.executable))
    REVIEWED.mkdir(exist_ok=True)
    name = f"{dt.date.today().isoformat()}-{slugify(src.stem)}"
    bundle = REVIEWED / name
    k = 2
    while bundle.exists() or (READY / name).exists() or (ATTENTION / name).exists():
        bundle = REVIEWED / f"{name}-{k}"
        k += 1
    bundle.mkdir()
    deck = bundle / src.name
    st = {
        "pipeline_version": PIPELINE_VERSION,
        "criteria_version": "1.0",
        "criteria_sha256": sha256(CRITERIA_FILE),
        "bundle": bundle.name,
        "deck_file": deck.name,
        "deck_sha256": sha256(src),
        "stage": STAGE1,
        "slide_count": 0,
        "attempts": {"stage1": 0, "stage2": 0},
        "history": [],
    }
    log(st, "created", f"from 01-inbox/{src.name}")
    save_status(bundle, st)          # status first, so a crash never leaves a bundle without one
    shutil.move(str(src), str(deck))

    if deck.suffix.lower() != ".pptx":
        st["slide_count"] = 0
        save_status(bundle, st)
        _fail(bundle, st, f"Only .pptx files are supported, got '{deck.suffix}'. Save the deck as .pptx and upload it again.")
        return
    try:
        md, slides = extract_pptx(deck)
    except (Exception, SystemExit) as exc:
        st["slide_count"] = 0
        save_status(bundle, st)
        _fail(bundle, st, f"Could not read the deck ({exc.__class__.__name__}: {exc}).")
        return

    st["slide_count"] = len(slides)
    title = next((s["title"] for s in slides if s["title"]), src.stem)
    (bundle / "extracted.md").write_text(md, encoding="utf-8")
    sections = "\n\n".join(
        f"### Slide {s['number']}: {s['title'] or '(no title)'}\n\n"
        "{{FILL: findings for this slide with changelog IDs, or \"No issues.\"}}" for s in slides)
    values = {"TITLE": title, "SOURCE": deck.name, "SLIDE_COUNT": len(slides), "SLIDE_SECTIONS": sections}
    (bundle / "REVIEW.md").write_text(fill((TEMPLATES / "REVIEW.md").read_text(encoding="utf-8"), values), encoding="utf-8")
    (bundle / "CHANGELOG.md").write_text(fill((TEMPLATES / "CHANGELOG.md").read_text(encoding="utf-8"), values), encoding="utf-8")
    st["fingerprints"] = {"extracted.md": sha256(bundle / "extracted.md"), deck.name: st["deck_sha256"]}
    log(st, "stage1-started", f"{len(slides)} slides extracted")
    save_status(bundle, st)
    print(f"BUNDLE: {rel(bundle)}")
    print(f"Deck has {len(slides)} slides. Now read _system/REVIEW-CRITERIA.md, the example, and {rel(bundle)}/extracted.md.")


def _fail(bundle: Path, st: dict, reason: str) -> None:
    st["stage"] = DONE_ATTENTION
    st["needs_attention_reason"] = reason
    log(st, "moved-to-needs-attention", reason)
    save_status(bundle, st)
    dest = move_bundle(bundle, ATTENTION)
    (dest / "REASON.md").write_text(f"# Why this needs attention\n\n{reason}\n\nTime: {now()}\n", encoding="utf-8")
    print(f"MOVED TO: {rel(dest)}")
    print(f"Reason: {reason}")
    print("Stop here. A human will look at this bundle.")


def _bundle_arg(p: str) -> tuple[Path, dict]:
    bundle = resolve(p)
    if not bundle.is_dir():
        die(f"{p} is not a folder.")
    return bundle, load_status(bundle)


def _criteria_unchanged(bundle: Path, st: dict) -> bool:
    if sha256(CRITERIA_FILE) != st["criteria_sha256"]:
        _fail(bundle, st, "REVIEW-CRITERIA.md changed while this bundle was being processed. Re-run on the new criteria.")
        return False
    return True


def cmd_complete_stage1(args) -> None:
    bundle, st = _bundle_arg(args.bundle)
    if st["stage"] != STAGE1:
        die(f"Bundle is in stage '{st['stage']}', not '{STAGE1}'.")
    if not _criteria_unchanged(bundle, st):
        return
    st["attempts"]["stage1"] += 1
    errs, info = check_stage1(bundle, st)
    edits = info.pop("_edits", [])
    deck = bundle / st["deck_file"]
    revised = deck.with_name(f"{deck.stem} (revised){deck.suffix}")
    if not errs and edits:
        errs = apply_edits(deck, revised, edits)
    if errs:
        log(st, "stage1-check-failed", f"attempt {st['attempts']['stage1']}: {len(errs)} error(s)")
        save_status(bundle, st)
        print(f"CHECK FAILED (attempt {st['attempts']['stage1']} of {MAX_ATTEMPTS}):")
        for e in errs:
            print(f"  - {e}")
        if st["attempts"]["stage1"] >= MAX_ATTEMPTS:
            _fail(bundle, st, f"Stage 1 output failed the structure check {MAX_ATTEMPTS} times. Last errors: " + " / ".join(errs[:5]))
        else:
            print("Fix ONLY these issues and run complete-stage1 again.")
            sys.exit(1)
        return
    if edits:
        md, _ = extract_pptx(revised)
        (bundle / "extracted-revised.md").write_text(md.replace("# Extracted content:", "# Extracted content (REVISED COPY):", 1), encoding="utf-8")
        st["revised_deck_file"] = revised.name
        st["fingerprints"][revised.name] = sha256(revised)
        st["fingerprints"]["extracted-revised.md"] = sha256(bundle / "extracted-revised.md")
    for f in ("REVIEW.md", "CHANGELOG.md"):
        st["fingerprints"][f] = sha256(bundle / f)
    st["stage1_result"] = info
    st["stage"] = AWAITING2
    log(st, "stage1-completed", json.dumps(info))
    save_status(bundle, st)
    made = f" Applied {len(edits)} Edit(s) to '{revised.name}'." if edits else " No Edits, so no revised copy."
    print(f"OK: stage 1 complete for {rel(bundle)}. Verdict '{info['verdict']}', "
          f"{info['high']} High / {info['medium']} Medium / {info['low']} Low.{made} End the session.")


def cmd_begin_stage2(args) -> None:
    bundle, st = _bundle_arg(args.bundle)
    if st["stage"] != AWAITING2:
        die(f"Bundle is in stage '{st['stage']}', not '{AWAITING2}'.")
    for name, expected in st["fingerprints"].items():
        if sha256(bundle / name) != expected:
            _fail(bundle, st, f"{name} changed after stage 1 completed. The review can no longer be trusted.")
            return
    title = field((bundle / "REVIEW.md").read_text(encoding="utf-8"), "Source file") or bundle.name
    (bundle / "QUALITY-CHECK.md").write_text(
        fill((TEMPLATES / "QUALITY-CHECK.md").read_text(encoding="utf-8"), {"TITLE": title}), encoding="utf-8")
    st["stage"] = STAGE2
    log(st, "stage2-started")
    save_status(bundle, st)
    print(f"OK: {rel(bundle)}/QUALITY-CHECK.md created. REVIEW.md and CHANGELOG.md are now locked.")


def cmd_complete_stage2(args) -> None:
    bundle, st = _bundle_arg(args.bundle)
    if st["stage"] != STAGE2:
        die(f"Bundle is in stage '{st['stage']}', not '{STAGE2}'.")
    if not _criteria_unchanged(bundle, st):
        return
    for name, expected in st.get("fingerprints", {}).items():
        if name != "QUALITY-CHECK.md" and (not (bundle / name).exists() or sha256(bundle / name) != expected):
            _fail(bundle, st, f"{name} was changed after stage 1. Stage 2 must never edit stage-1 files, so this review can no longer be trusted.")
            return
    st["attempts"]["stage2"] += 1
    errs, info = check_stage2(bundle, st)
    if errs:
        log(st, "stage2-check-failed", f"attempt {st['attempts']['stage2']}: {len(errs)} error(s)")
        save_status(bundle, st)
        print(f"CHECK FAILED (attempt {st['attempts']['stage2']} of {MAX_ATTEMPTS}):")
        for e in errs:
            print(f"  - {e}")
        if st["attempts"]["stage2"] >= MAX_ATTEMPTS:
            _fail(bundle, st, f"Stage 2 output failed the structure check {MAX_ATTEMPTS} times. Last errors: " + " / ".join(errs[:5]))
        else:
            print("Fix ONLY these issues in QUALITY-CHECK.md and run complete-stage2 again.")
            sys.exit(1)
        return
    st["stage2_result"] = info
    st["fingerprints"]["QUALITY-CHECK.md"] = sha256(bundle / "QUALITY-CHECK.md")
    if info["qc_verdict"] == "PASS":
        st["stage"] = DONE_READY
        log(st, "moved-to-ready-for-human")
        save_status(bundle, st)
        dest = move_bundle(bundle, READY)
        print(f"PASS: moved to {rel(dest)}. End the session.")
    else:
        _fail(bundle, st, f"Quality check FAILED on {', '.join(info['qc_no'])}. See QUALITY-CHECK.md.")


def cmd_fail(args) -> None:
    bundle, st = _bundle_arg(args.bundle)
    if st["stage"] in (DONE_READY, DONE_ATTENTION):
        die(f"Bundle is already finished ({st['stage']}).")
    _fail(bundle, st, args.reason)


def cmd_check(args) -> None:
    bundle, st = _bundle_arg(args.bundle)
    if st["stage"] == STAGE1:
        errs, _ = check_stage1(bundle, st)
    elif st["stage"] == STAGE2:
        errs, _ = check_stage2(bundle, st)
    else:
        print(f"Bundle is in stage '{st['stage']}'. Nothing to check.")
        return
    if errs:
        print("Issues found:")
        for e in errs:
            print(f"  - {e}")
        sys.exit(1)
    print("No issues found.")


_OPS = {ast.Add: operator.add, ast.Sub: operator.sub, ast.Mult: operator.mul, ast.Div: operator.truediv,
        ast.Pow: operator.pow, ast.Mod: operator.mod, ast.USub: operator.neg, ast.UAdd: operator.pos}
_FUNCS = {"round": round, "abs": abs, "min": min, "max": max, "sum": lambda *a: sum(a[0]) if len(a) == 1 else sum(a)}


def _eval(node):
    if isinstance(node, ast.Expression):
        return _eval(node.body)
    if isinstance(node, ast.Constant) and isinstance(node.value, (int, float)):
        return node.value
    if isinstance(node, ast.BinOp) and type(node.op) in _OPS:
        return _OPS[type(node.op)](_eval(node.left), _eval(node.right))
    if isinstance(node, ast.UnaryOp) and type(node.op) in _OPS:
        return _OPS[type(node.op)](_eval(node.operand))
    if isinstance(node, (ast.List, ast.Tuple)):
        return [_eval(e) for e in node.elts]
    if isinstance(node, ast.Call) and isinstance(node.func, ast.Name) and node.func.id in _FUNCS:
        return _FUNCS[node.func.id](*[_eval(a) for a in node.args])
    raise ValueError("only numbers, + - * / ** %, brackets and round/abs/min/max/sum are allowed")


def cmd_calc(args) -> None:
    expr = args.expression
    try:
        result = _eval(ast.parse(expr, mode="eval"))
    except Exception as exc:
        die(f"cannot calculate {args.expression!r}: {exc}")
    print(f"{args.expression} = {round(result, 6) if isinstance(result, float) else result}")


def cmd_status(args) -> None:
    for folder in (INBOX, REVIEWED, READY, ATTENTION):
        print(f"\n{folder.name}/")
        if folder == INBOX:
            for p in sorted(folder.iterdir()):
                if p.is_file() and not p.name.startswith("."):
                    print(f"  {p.name}")
            continue
        for b in bundles(folder):
            st = load_status(b)
            r = st.get("stage1_result", {})
            extra = f" | {r.get('document_type')} | {r.get('verdict')}" if r else ""
            q = st.get("stage2_result", {}).get("qc_verdict")
            print(f"  {b.name}  [{st['stage']}]{extra}{' | QC ' + q if q else ''}")


def main() -> None:
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = p.add_subparsers(dest="cmd", required=True)
    s = sub.add_parser("next"); s.add_argument("--stage", type=int, choices=[1, 2], required=True); s.set_defaults(f=cmd_next)
    s = sub.add_parser("start"); s.add_argument("file"); s.set_defaults(f=cmd_start)
    for name, fn in (("complete-stage1", cmd_complete_stage1), ("begin-stage2", cmd_begin_stage2),
                     ("complete-stage2", cmd_complete_stage2), ("check", cmd_check)):
        s = sub.add_parser(name); s.add_argument("bundle"); s.set_defaults(f=fn)
    s = sub.add_parser("fail"); s.add_argument("bundle"); s.add_argument("--reason", required=True); s.set_defaults(f=cmd_fail)
    s = sub.add_parser("calc"); s.add_argument("expression"); s.set_defaults(f=cmd_calc)
    s = sub.add_parser("status"); s.set_defaults(f=cmd_status)
    s = sub.add_parser("doctor"); s.set_defaults(f=cmd_doctor)
    s = sub.add_parser("repair"); s.add_argument("bundle"); s.set_defaults(f=cmd_repair)
    args = p.parse_args()
    args.f(args)


if __name__ == "__main__":
    main()
