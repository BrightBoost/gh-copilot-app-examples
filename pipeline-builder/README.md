# Pipeline Builder: build your own agent workflow, safely

This folder contains an AI agent, the **Pipeline Builder**, that helps you turn a piece of your own work into a
small automated workflow, without programming. It interviews you, checks the idea for safety, shows you a plan,
builds the files after your OK, explains everything as it goes, and coaches you through testing and automating.

## Start (5 minutes)

1. **Make a copy of this whole folder** for each pipeline you want to build, e.g. `Documents/weekly-summary`.
   Don't build inside the review pipeline folder from the demo.
2. Open the copy in the **GitHub Copilot app**: sidebar, **+**, *Local folder or repository*.
3. Start a new session. Under the prompt box, choose **Local repository** (not *New worktree*).
4. Pick the agent **`pipeline-builder`** (agent picker, or type `/agent`). Choose the best model available.
5. Type: **`Hi! I'd like to build a pipeline.`** The builder takes it from there.

Already built one? Open a session with `pipeline-builder` and say **"Explain my pipeline"**,
**"Change something"**, **"Safety review"** or **"Something went wrong"**.

## What to expect

| Phase | What happens | Your role |
|---|---|---|
| 1. Welcome | The builder explains what you'll do together | Choose Dutch or English; name the task |
| 2. Interview | Short questions with examples | Answer; give real (anonymised) examples |
| 3. Safety check | Risk level R1, R2 or R3, and what that means | Read it; ask if unclear |
| 4. Plan | Folder flow, agents, criteria, guardrails | **Check what each agent may never change.** Say "go" or what to change |
| 5. Build | Files appear, with a short explanation per group | Follow along |
| 6. Coach | Testing by hand, then creating automations | Do the clicks; judge the results |

**Nothing runs and nothing leaves this folder without your OK.**

## Safety built into this folder

- The builder follows `_builder/SAFETY.md`. It **won't build** anything that sends, submits, pays or deletes on your
  behalf, judges individual people, or handles passwords. It offers a safe alternative instead.
- Anything that works outside this folder (a browser, email, other apps) is **risk level R3**. The builder only makes
  the preparation part and refers you to the trainer or IT.
- A guard (`.github/hooks/builder-guard.json`) checks every action of every agent in this folder. It blocks deleting,
  installing software, using the internet, and changing the builder's own rules. The guard needs **Python 3** on your
  computer. Without Python, the instructions still apply, but nothing enforces them in code.

## Folder contents

| Path | What it is |
|---|---|
| `.github/agents/pipeline-builder.agent.md` | The builder's job description |
| `.github/hooks/builder-guard.json` | Switches on the always-on guard |
| `_builder/INTERVIEW.md` | The questions the builder asks |
| `_builder/SAFETY.md` | Risk levels, red lines, required guardrails G1 to G15, safety review checklist |
| `_builder/BLUEPRINT.md` | Exactly how a pipeline is built: folders, files, rules, self-check |
| `_builder/GLOSSARY.md` | Plain-language explanations the builder uses |
| `_builder/APP-STEPS.md` | Click-by-click coaching steps for the Copilot app |
| `_builder/skeletons/` | Starting versions of every file the builder generates |
| `_builder/examples/` | A complete example specification (weekly team summary) |
| `_builder/scripts/builder_guard.py` | The guard itself |

After building, your pipeline's own files appear next to these: `PIPELINE-SPEC.md`, `_system/`, extra agents in
`.github/agents/`, and the numbered folders `01-inbox/` and so on.

## Before you use real data

Check your organisation's AI policy: may this kind of information be processed with GitHub Copilot?
Start with test examples and anonymised data.
