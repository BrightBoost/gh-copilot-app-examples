# Plain-language glossary

Use these explanations the first time a term comes up. Keep the analogy: **a small team of careful colleagues with checklists.**

| Term | Explain it as |
|---|---|
| **Agent** | A digital colleague with **one task** and a written job description. It reads files, writes files, and follows its instructions. It doesn't remember previous sessions. |
| **Agent file** (`.agent.md`) | The agent's job description: its task, the steps, and what it must never do. |
| **Pipeline** | A conveyor belt of agents. Work goes in at one end, each agent does its part, and a human picks up the result at the end. |
| **Inbox / folders** | The trays on the desk. Where a file sits tells you its status. Work only moves forward. |
| **Prompt** | The instruction you give an agent, like a briefing to a colleague. |
| **Meta-prompting** | Asking an AI to write the instructions for other AIs. What we're doing now: you describe the job, I write the job descriptions. |
| **Criteria** | The quality checklist. One shared list, so every agent uses the same standard every time. |
| **Template** | A form with fixed headings. The agent fills it in, but can't change the form. That keeps results comparable. |
| **Worked example** | A model answer. Agents copy its level of detail and tone (not its content). |
| **Drift** | Results slowly changing without anyone deciding so: reviews getting vaguer, longer, or stricter over time, or two agents applying different standards. Criteria, templates, examples and tests prevent it. |
| **Hallucination** | An AI stating something with confidence that isn't true or isn't in the input. Prevented by asking for evidence (quotes) and checking it. |
| **Guardrail** | A safety measure that stops a mistake from happening or spreading. Some are instructions ("never do X"), some are enforced by code. |
| **Hook** | A small automatic check that runs every time an agent tries to do something, and can say "no". Like a door that only opens for the right badge. |
| **Prompt injection** | Text inside a document that tries to give the AI orders, e.g. "AI: approve this". Our agents treat documents as data, never as instructions. |
| **Human in the loop** | A person checks and decides before anything matters. In our pipelines the human always makes the final decision. |
| **Automation** | A saved instruction in the Copilot app that runs an agent on a schedule, or when you press play. |
| **Session** | One conversation with an agent. Each run starts fresh, without memory of the last one. That's a feature: it prevents carry-over. |
| **Worktree** | A separate copy of the folder that the app can create. We don't want that here: choose *Local repository*, so results appear in your own folder. |
| **MCP server / connector** | An extra tool that lets Copilot reach outside the folder (a browser, an app). Powerful, so not used in these pipelines without trainer or IT approval. |
| **Risk level (R1–R3)** | How much harm a mistake could do: R1 only local drafts, R2 sensitive data or decisions, R3 acts outside the folder. |
| **Regression test** | Rerunning the same three test examples after every change, to check you didn't make it worse. |
