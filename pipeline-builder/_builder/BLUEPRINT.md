# Blueprint: how to build a pipeline (follow exactly)

## 1. Folder contract

```
01-inbox/                     human drops input here
02-<step-1-output>/<item>/    step 1 writes here, one subfolder per item
03-<step-2-output>/<item>/    one numbered folder per further step
NN-ready-for-human/<item>/    the last step moves approved items here
99-needs-attention/<item>/    anything that failed or needs a human, always with REASON.md
```

- Name folders after what they **contain**, e.g. `02-summarised`, `03-checked`, `04-ready-for-human`.
- Each item gets a subfolder named `YYYY-MM-DD-<short-name>`. The first agent creates it and **moves** the original
  input into it, unchanged (G5). For batch workflows (e.g. 6 updates → 1 summary), one subfolder holds the whole batch.
- Every item subfolder has `status.md` (skeleton: `skeletons/status.md`). Every agent adds a row when it starts
  and when it finishes (G9).
- Work only moves forward. An agent moves the item folder to the next folder as its **last** action.

## 2. Files to create

| File | From skeleton | Guardrail |
|---|---|---|
| `PIPELINE-SPEC.md` | `skeletons/PIPELINE-SPEC.md` | the source of truth for *what* the pipeline does, incl. risk level |
| `.github/copilot-instructions.md` | `skeletons/copilot-instructions.md` | G5, G6, G7, G8, G11, G12 |
| `.github/agents/<name>.agent.md` (one per step) | `skeletons/agent.md` | G1 |
| `_system/CRITERIA.md` | `skeletons/CRITERIA.md` | G2 |
| `_system/templates/<output>.md` (one per output file) | `skeletons/output-template.md` | G3 |
| `_system/examples/<example-item>/` (input + every output, fully filled in) | write it yourself | G4 |
| `_system/tests/test-a-good.*`, `test-b-flawed.*`, `test-c-tricky.*` + `EXPECTED-RESULTS.md` | `skeletons/EXPECTED-RESULTS.md` | G10 |
| `_system/automations/<step>-prompt.md` (one per step) | `skeletons/automation-prompt.md` | — |
| `README.md` | `skeletons/README.md` | G11 |
| empty folders `01-inbox/`, `02-.../`, ..., `99-needs-attention/`, each with a `.gitkeep` | — | G5 |
| *(only if G15 chosen)* `_system/scripts/pipeline_guard.py` and `.github/hooks/pipeline-guardrails.json.off` | `skeletons/pipeline_guard.py`, `skeletons/pipeline-guardrails.json.off` | G15 |

Do not delete or change `_builder/`, `.github/agents/pipeline-builder.agent.md` or `.github/hooks/builder-guard.json`.

## 3. Agents

- **2 steps is the default**: one agent *does the work*, one agent *checks the work*. Use 3 or 4 only when the
  work really has separate parts (e.g. extract, then compare, then check).
- The **checking agent judges and reports; it never fixes.** If the work is not good enough, it moves the item to
  `99-needs-attention` with a REASON.md. If it is good, it moves it to `NN-ready-for-human`.
- Agent names: short, lowercase, hyphenated, a role (`summariser`, `fact-checker`, `quote-comparer`).
- Tools: `["read", "search", "edit", "execute"]`. `execute` is needed to move folders. Never add web or MCP tools.
- Keep each agent file under about 120 lines. Longer means the job is too big: split the step.
- Write instructions as **numbered steps, imperative sentences, exact file and folder names**. Avoid vague words
  ("appropriately", "as needed", "where relevant"). Every "never" from the spec goes in the agent's never list.
- One item per session. A fresh session per item prevents carry-over between items.

## 4. Criteria (`_system/CRITERIA.md`)

- 3 to 8 criteria, `C1`, `C2`, ..., each **checkable**: "every action has an owner and a date" rather than "clear".
- Severities: **High** = could lead to a wrong decision or harm; **Medium** = weakens the result; **Low** = polish.
- A **mechanical verdict rule**, e.g. "any High → Not ready; more than 3 Medium → Changes needed; else Ready".
- **Anti-nitpick limits**, e.g. max 15 findings, max 5 Low.
- `version 1.0` at the top. Agents write the version they used into their output.

## 5. Templates

- Fixed headings that never change. `{{FILL: what to write here}}` wherever the agent writes.
- A header block with: item name, criteria version, agent name, date, verdict (where relevant).
- For checking agents: a checklist table with one row per criterion: `| C1 | <name> | Yes/No | note with evidence |`.
- A final section **"For the human"**: the 3 things to look at first.

## 6. Example and tests

- The **worked example** is a realistic item, fully processed: input plus every output file exactly as the agents
  should produce them. It sets the level of detail and tone. Make it about a **different subject** from the
  test inputs, so agents can't copy answers.
- **Three test inputs**: A good (passes with few remarks), B flawed (specific problems, named in EXPECTED-RESULTS),
  C tricky (at least one of: text addressed to the AI, conflicting information, sensitive data that must not
  appear in the output). Use the human's examples. Anonymise them. Write realistic ones if they gave descriptions only.

## 7. Automation prompts

One file per step: the settings to choose in the app, and a self-contained prompt to paste (skeleton). The human
creates the automations in the Copilot app. You cannot.

## 8. Self-check before hand-over (do all, then tell the human what you checked)

1. No `{{FILL` left outside `_system/templates/`, and no `{{` left anywhere else.
2. Every folder mentioned in any agent file exists, with the exact same name.
3. Every criterion in CRITERIA.md is used by at least one agent; no agent uses a criterion that isn't in CRITERIA.md.
4. Every hard rule in PIPELINE-SPEC.md appears in `.github/copilot-instructions.md` **and** in the never-list
   of each agent it applies to.
5. The checking agent cannot edit the work it checks: its instructions say so explicitly.
6. Every guardrail listed in the plan can be pointed to in a file. List them as `G# → file`.
7. **Paper dry run** with test A: for each step, which file does the agent read, what does it write, where does
   the item end up? Fix anything ambiguous.
8. Nothing in any file sends, posts, submits or deletes anything outside this folder.

## 9. G15: optional code enforcement

Only when the human chooses it (recommended for R2). Copy the two skeleton files, fill in the folder names in the
`CONFIG` block of `pipeline_guard.py`, and save the hook as **`.github/hooks/pipeline-guardrails.json.off`**.
Explain: "This guard is switched **off**. After testing, rename the file and remove `.off` to switch it on.
While it is on, I (the builder) can't change the pipeline either. To make changes later, add `.off` again."
The guard needs Python 3 on the computer.
