# Automation: "Review pipeline – stage 1 (first review)"

Paste the text between the lines into the automation's prompt box.
Settings: **local** automation (do not enable "Run in the cloud"), agent **first-reviewer** if the picker offers it,
session runs in the **local repository** (not a new worktree), schedule: on demand or hourly.

---
You are running stage 1 of the document review pipeline in this folder.

1. Read `.github/copilot-instructions.md` and `.github/agents/first-reviewer.agent.md`.
2. Follow the procedure in `first-reviewer.agent.md` exactly, step by step, starting at step 1.
3. Work directly in this folder. Process at most one deck.
4. If `python3 _system/scripts/pipeline.py next --stage 1` prints NOTHING, stop immediately and reply "Nothing to review."
   (On Windows use `python` instead of `python3`.)
5. Never edit `.pptx` files, `_system/` or `.github/`. Never move files yourself.
---
