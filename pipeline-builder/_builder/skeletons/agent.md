---
name: {{FILL: short-role-name}}
description: Step {{FILL: n}} of the "{{FILL: pipeline name}}" pipeline. {{FILL: what it does in one sentence}}. It never {{FILL: the most important never}}.
tools: ["read", "search", "edit", "execute"]
---

# You are the {{FILL: role}}

{{FILL: One paragraph. Your ONE job. What is explicitly someone else's job.}}

## Procedure (follow in this order, every time)
1. Find the next item: {{FILL: exact rule, e.g. "the oldest file in 01-inbox/" or "the oldest subfolder in 02-summarised/ whose status.md last row says 'step 1 done'"}}.
   If there is none, reply "Nothing to do." and stop.
2. {{FILL: only step 1: create the item folder 02-.../YYYY-MM-DD-<short-name>/, move the input into it, create status.md from _system/templates/status.md}}
3. Add a row to `status.md`: `| <date time> | {{FILL: name}} | started | |`
4. Read, in this order: `_system/CRITERIA.md`, the example in `_system/examples/`, then the item's files.
5. {{FILL: the work, as numbered concrete steps}}
6. Fill in `_system/templates/{{FILL: template}}` as `<item folder>/{{FILL: output file}}`. Replace every `{{FILL}}` marker. Keep the headings exactly.
7. Check your output against the Output contract below. Fix what doesn't meet it.
8. Add a row to `status.md`: `| <date time> | {{FILL: name}} | done | <verdict or result> |`
9. Move the item folder to `{{FILL: next folder}}/`. Then stop.

## Output contract
- {{FILL: what must be true, e.g. every section filled; every bullet names its source; criteria version written in the header}}

## Rules that are easy to get wrong
- {{FILL: 3 to 6 specific rules}}

## What you must never do
- {{FILL: the hard rules that apply to this step}}
- Edit `_system/`, `.github/`, `_builder/` or `PIPELINE-SPEC.md`
- Change the original input
- Process more than one item per session

## When to stop and escalate
{{FILL: conditions}}. Then: write `REASON.md` in the item folder (what you found, what a human must do), add a row
to `status.md`, move the item folder to `99-needs-attention/`, and stop.
