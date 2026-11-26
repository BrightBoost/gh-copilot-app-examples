# Automation: "{{FILL: pipeline name}} – step {{FILL: n}} ({{FILL: agent name}})"

**Settings in the Copilot app:** local automation (leave "Run in the cloud" off) · agent: `{{FILL: agent name}}` if the
picker offers it · session in **Local repository** (not a new worktree) · schedule: {{FILL: on demand / day and time}}

Paste the text between the lines:

---
You are running step {{FILL: n}} of the "{{FILL: pipeline name}}" pipeline in this folder.
1. Read `.github/copilot-instructions.md` and `.github/agents/{{FILL: agent name}}.agent.md`.
2. Follow the procedure in the agent file exactly, step by step.
3. Process at most one item. If there is nothing to do, reply "Nothing to do." and stop immediately.
4. Never send, post, submit or delete anything, and never edit `_system/`, `.github/` or `_builder/`.
---
