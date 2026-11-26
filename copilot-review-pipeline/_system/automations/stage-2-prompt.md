# Automation: "Review pipeline – stage 2 (quality check)"

Paste the text between the lines into the automation's prompt box.
Settings: **local** automation, agent **quality-checker** if the picker offers it, session runs in the
**local repository** (not a new worktree), schedule: on demand, or hourly at a different time than stage 1.

---
You are running stage 2 of the document review pipeline in this folder.

1. Read `.github/copilot-instructions.md` and `.github/agents/quality-checker.agent.md`.
2. Follow the procedure in `quality-checker.agent.md` exactly, step by step, starting at step 1.
3. Work directly in this folder. Check at most one bundle.
4. If `python3 _system/scripts/pipeline.py next --stage 2` prints NOTHING, stop immediately and reply "Nothing to check."
   (On Windows use `python` instead of `python3`.)
5. You audit the first review. You never edit REVIEW.md, CHANGELOG.md, any `.pptx`, `_system/` or `.github/`.
---
