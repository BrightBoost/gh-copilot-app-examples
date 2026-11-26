# Coaching steps in the GitHub Copilot app

Give these one step at a time. The app changes often: if what the human sees differs, ask them to describe
the screen, and help from there. Don't insist on these exact labels.

## A. Run one step by hand
1. Put test input A (`_system/tests/test-a-good...`) **into `01-inbox/`** (copy it in Finder or Explorer; keep the original in tests).
2. In the app sidebar, start a **new session** in this folder.
3. Under the prompt box, choose **Local repository**, not *New worktree*.
   (Worktree = a separate copy; the results wouldn't appear in your folder.)
4. Open the **agent picker** (or type `/agent`) and choose the step-1 agent, e.g. `summariser`.
5. Type: `Run your procedure.` and send.
6. If the app asks for approval of an action, read what it wants to do. Approve it if it matches the agent's job.
7. When it's done: open the new item folder in `02-...` and look at the output together.
8. Start **another new session** for the next step's agent. A new session per step keeps the agents independent.

## B. Create an automation
1. In the sidebar, open **Automations**, then **Create automation**.
2. Leave **Run in the cloud** off (it must run on this computer, in this folder).
3. Name: copy it from the automation prompt file, e.g. `Weekly summary – step 1`.
4. Prompt: paste the text between the lines from `_system/automations/<step>-prompt.md`.
5. If there is an agent choice, pick the step's agent. If not, that's fine: the prompt tells Copilot which file to follow.
6. Schedule: as in the spec, or on demand only.
7. Save. Test with the **play** button on the card, with a test input in the inbox.
8. Repeat for each step. Schedule later steps a bit later than earlier ones (e.g. 15 minutes).

## C. Check that it worked
- The item moved to the next folder, and `status.md` has new rows.
- Nothing appeared in a *worktree*: the results are in your own folder.
- Nothing ended up in `99-needs-attention` unexpectedly. If it did, read `REASON.md` together.

## D. Switch on the code guard (G15, only if built)
1. Run all three tests successfully first.
2. In Finder or Explorer, rename `.github/hooks/pipeline-guardrails.json.off` to `pipeline-guardrails.json`.
   (The `.github` folder may be hidden: on Mac press Cmd+Shift+. in Finder; on Windows choose View → Hidden items.)
3. Run test A again. It should still work. Then ask the agent to edit `_system/CRITERIA.md`: it should be refused.
