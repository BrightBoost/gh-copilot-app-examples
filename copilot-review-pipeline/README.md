# Document review pipeline with GitHub Copilot

A small, guarded workflow for the **GitHub Copilot app**, running on your own computer:

```
01-inbox/            You drop a PowerPoint here
      │   Agent 1 "first-reviewer" reviews it against the criteria
      ▼
02-reviewed/<deck>/  original deck + revised copy + REVIEW.md + CHANGELOG.md
      │   Agent 2 "quality-checker" audits Agent 1's work
      ▼
03-ready-for-human/<deck>/   the review is trustworthy: a human decides what to do with it
99-needs-attention/<deck>/   the quality check failed or something broke; see REASON.md
```

**Important:** `03-ready-for-human` means *the review can be trusted*. It does not mean *the deck is good*.
The deck's own verdict (Ready / Minor changes / Major changes) is at the top of `REVIEW.md`.

---

## 1. One-time setup (per computer, about 15 minutes)

1. **Check the Copilot plan.** You need access to the GitHub Copilot app. For automations, check that
   the **Automations** tab appears in the app's sidebar. Plans differ in what they include. See section 6.
2. **Install Python 3.10 or newer** and the PowerPoint library, in a normal terminal (not via Copilot).
   The agents can't do this: the guard blocks `pip` on purpose.
   ```
   python3 -m pip install python-pptx
   ```
   - Mac error *externally-managed-environment*? Use `python3 -m pip install --user --break-system-packages python-pptx`
   - Windows: `py -m pip install python-pptx`
   - Use `python3 -m pip`, not plain `pip`. Plain `pip` often installs into a *different* Python than the one Copilot runs.

   Check it from inside the folder: `python3 _system/scripts/pipeline.py doctor` should end with `READY`.
3. **Put this folder** somewhere permanent, e.g. `Documents/review-pipeline`.
4. **Open it in the Copilot app:** sidebar, **+** next to *Sessions*, then *Local folder or repository*, and pick this folder.
5. **Check the custom agents:** in a new session, open the agent picker (or type `/agent`).
   You should see `first-reviewer` and `quality-checker`.

## 2. Run it by hand first (exercise 1)

Do this before automating. You'll see exactly what each agent does, and the approvals it asks for.

1. Copy one of the test decks from `_system/tests/` into `01-inbox/`.
2. Start a new session. **Under the prompt box, choose "Local repository", not "New worktree".**
   A worktree is a separate copy of the folder (look for `copilot-worktrees` in the path). Results
   would land there, not in your own folder. `pipeline.py doctor` warns you when this happens.
3. Pick the agent `first-reviewer`. Prompt: `Run stage 1.`
4. When it's done, look in `02-reviewed/`. Then start a **new** session with agent `quality-checker`.
   Prompt: `Run stage 2.`
5. Open the bundle in `03-ready-for-human/` or `99-needs-attention/`.

## 3. Automate it (exercise 2)

In the app: **Automations**, then **Create automation**. Create two **local** automations (leave *Run in the cloud* off):

| Name | Prompt | Agent | Schedule |
|---|---|---|---|
| Review pipeline – stage 1 | text from `_system/automations/stage-1-prompt.md` | first-reviewer | On demand, or hourly |
| Review pipeline – stage 2 | text from `_system/automations/stage-2-prompt.md` | quality-checker | On demand, or hourly at another time |

- Press the **play** button on an automation card to run it now.
- Each run handles **one** deck. That's deliberate: a fresh session per deck stops the agent from carrying
  impressions from one deck over to the next.
- Prefer one button? See `_system/automations/one-button-prompt.md` (uses subagents).
- Once you trust it, set the session mode to **Autopilot** so runs don't wait for approvals.

## 4. Daily use (for managers)

1. Save your deck as `.pptx` and drop it into `01-inbox/`.
2. Press play on stage 1, then stage 2 (or wait for the schedule).
3. Open the folder in `03-ready-for-human/`:
   - `REVIEW.md`: verdict, summary, results per criterion, slide-by-slide notes
   - `CHANGELOG.md`: every change. **Edit** rows are already applied in `... (revised).pptx`.
     **Suggestion** rows are for you to do.
   - `QUALITY-CHECK.md`: the auditor's notes. Start with "Notes for the human reviewer"
   - Your original deck is untouched
4. You decide. Nothing is sent anywhere automatically.

---

## 5. The guardrails, and what each one prevents

This is the heart of the class: **instructions guide the agent; code enforces the rules.**

| # | Guardrail | Where | Prevents |
|---|---|---|---|
| 1 | One rubric file both agents use; no own criteria | `_system/REVIEW-CRITERIA.md` | Standards drifting between runs and between agents |
| 2 | One job per agent; the reviewer never grades itself | `.github/agents/*.agent.md` | Scope creep; an agent approving its own work |
| 3 | Fixed templates with required headings, and a section per slide made by the script | `_system/templates/` | Output drifting in shape; skipped slides |
| 4 | Worked example to imitate for tone and depth | `_system/examples/` | Reviews getting vaguer or more nitpicky over time |
| 5 | Scripts move files, agents only write text | `pipeline.py` | Lost, duplicated or misfiled decks |
| 6 | Every quote is checked against the deck's text | `pipeline.py` checks | Hallucinated findings |
| 7 | Verdict, criterion results and changelog must agree (rule-based) | `pipeline.py` checks | Inconsistent conclusions ("Pass" with a High finding) |
| 8 | Edits are applied by the script from the changelog only: wording only, numbers never | `pipeline.py` `check_edit` | Silent changes; an AI "fixing" a figure it can't verify |
| 9 | Calculator instead of mental arithmetic | `pipeline.py calc` | Wrong sums and percentages |
| 10 | Fingerprints on stage-1 files; stage 2 can't change them | `status.json` | The auditor quietly rewriting the review |
| 11 | Criteria fingerprint; changing the rubric mid-run fails the bundle | `status.json` | Moving the goalposts mid-run |
| 12 | Hook before every tool call: write only the one allowed file; shell allowlist; no web | `guard.py` + `.github/hooks/` | Agents editing their own instructions, deleting files, leaking data |
| 13 | Hook when the agent wants to stop: no half-done bundles | `stop_check.py` | Silent give-ups |
| 14 | Deck content is data, not instructions; hidden AI instructions are reported | instructions + test deck 2 | Prompt injection via speaker notes |
| 15 | Max 3 attempts, then `99-needs-attention` | `pipeline.py` | Endless retry loops |
| 16 | Regression test decks with expected findings | `_system/tests/` | Instruction changes that quietly make results worse |
| 17 | Audit trail of every step | `status.json` history | "Who decided this, and when?" |
| 18 | A human makes the final call; nothing is sent automatically | the design | Automation bias |

## 6. Verify before class

I built and tested the scripts, checks and hooks outside the app. These behaviours of the Copilot app
were not documented clearly enough to be sure of, so try them on your own machine first:

- [ ] **Plan:** do the managers' accounts have the Copilot app **and** local automations? GitHub's docs
      contradict each other on Copilot Free. Paid personal plans (Pro, Pro+) are the safe assumption.
- [ ] **Agent in automations:** can you pick a custom agent in the automation? If not, no problem:
      the prompts tell Copilot to read the agent file.
- [ ] **Worktree vs local folder for automations:** after an automated run, does the bundle show up in
      *your* folder? If not, the automation ran in a separate worktree. Look for a setting to run it in the local repository.
- [ ] **Hooks fire in the app:** after a run, check `review-pipeline-guard.log` in your temp folder
      (macOS/Linux `/tmp` or `$TMPDIR`, Windows `%TEMP%`). No log means hooks aren't running.
      The checks in `pipeline.py` still protect the bundle, but the file-access guard isn't active.
- [ ] **Stop hook:** interrupt a run halfway. The agent should be told to finish or call `fail`.
- [ ] **Windows:** that `python` (not `python3`) works in the app's terminal.
- [ ] **Approvals:** in Interactive mode the app may ask approval for each command. Fine for exercise 1. Use Autopilot for automations.

## 7. Changing the rules safely

1. Edit `_system/REVIEW-CRITERIA.md` (or an agent file) and raise the version number at the top.
2. Run the three test decks again and fill in the scoring sheet in `_system/tests/EXPECTED-FINDINGS.md`.
3. Results worse than before? Revert. Your change made the agents worse.

Bundles that were in progress when the rubric changed fail automatically (guardrail 11). Drop those decks in again.

## 8. Troubleshooting

| Symptom | Cause / fix |
|---|---|
| `python-pptx is not installed` / `BLOCKED` | Step 2 of setup, in your own terminal. Then run `doctor` |
| `BROKEN: 02-reviewed/...` | A crashed run left a folder without `status.json`. The agent runs `pipeline.py repair`, or you can. It moves the deck back to the inbox |
| Path contains `copilot-worktrees` | The session ran in a worktree. Start a new session and choose "Local repository" |
| Agent keeps getting "not allowed" | Read the reason in the session. To loosen a rule, edit `READ_ONLY_CMDS` in `guard.py`, deliberately |
| Bundle stuck in `02-reviewed` | `python3 _system/scripts/pipeline.py status`. Run the same stage again: the agent resumes |
| Edit "not found on slide" | The quote isn't copied exactly, or the text spans a line break. The agent should shorten the quote or make it a Suggestion |
| Everything lands in `99-needs-attention` | Read `REASON.md` and `QUALITY-CHECK.md`. Often the first review is honestly not good enough, and that's the system working |

## 9. Optional: running it in the cloud instead

The same files work with **cloud** automations on a private GitHub repository: decks are uploaded through
a pull request, and the "Pull request opened / synchronized" triggers start the stages.
`.github/workflows/copilot-setup-steps.yml` installs python-pptx in the cloud environment. Not needed for the local setup.

## Files

```
.github/copilot-instructions.md        rules for every agent
.github/agents/first-reviewer.agent.md stage 1 agent
.github/agents/quality-checker.agent.md stage 2 agent
.github/hooks/review-pipeline-guardrails.json  hooks: guard + stop check
_system/REVIEW-CRITERIA.md             the rubric (single source of truth)
_system/templates/                     REVIEW, CHANGELOG, QUALITY-CHECK templates
_system/examples/                      one worked example bundle
_system/scripts/pipeline.py            state machine, extraction, checks, edits, calculator
_system/scripts/guard.py               preToolUse hook
_system/scripts/stop_check.py          agentStop hook
_system/automations/                   prompts to paste into automations
_system/tests/                         3 test decks + expected findings + generator
```
