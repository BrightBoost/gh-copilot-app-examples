# {{FILL: pipeline name}}

{{FILL: one sentence: what it does}}

```
{{FILL: folder diagram}}
```

## Daily use
1. {{FILL: put input in 01-inbox, how}}
2. {{FILL: press play / wait for the schedule}}
3. Open the result in `{{FILL: ready folder}}/`. Look at "For the human" first.
4. Anything in `99-needs-attention/`? Read its `REASON.md`.
5. **You decide.** Nothing is sent anywhere automatically.

## What it protects against
{{FILL: the guardrails, one line each, in plain language}}

## What it does NOT protect against
{{FILL: copy from PIPELINE-SPEC.md}}

## Changing it
Open a session with the agent `pipeline-builder` and say "Change something" or "Safety review".
After every change, rerun the three tests in `_system/tests/` and fill in the scoring sheet.
