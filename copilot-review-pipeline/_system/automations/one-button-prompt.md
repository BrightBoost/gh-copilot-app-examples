# Optional: one automation that runs both stages

Use this if you prefer a single play button over two automations. It asks Copilot to run each stage as a
**subagent**, which gets its own fresh context. That keeps the two reviews independent.
Try the two separate automations first. Use this only if subagents work in your version of the app.

---
Run the document review pipeline in this folder, one deck at a time:

1. Run stage 1 as a subagent using the custom agent `first-reviewer`. Tell it: "Follow
   .github/agents/first-reviewer.agent.md exactly." Wait for it to finish.
2. Then run stage 2 as a separate subagent using the custom agent `quality-checker`. Tell it: "Follow
   .github/agents/quality-checker.agent.md exactly." Do not pass it any opinion from stage 1.
   It must form its own judgement from the files.
3. Repeat steps 1 and 2 until `python3 _system/scripts/pipeline.py next --stage 1` prints NOTHING,
   with a maximum of 5 decks.
4. Finish with the output of `python3 _system/scripts/pipeline.py status`.

You do not review anything yourself, and you never edit files yourself.
---
