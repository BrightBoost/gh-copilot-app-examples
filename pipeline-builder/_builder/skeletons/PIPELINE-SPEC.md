# Pipeline specification: {{FILL: pipeline name}}

- **Version:** 1.0
- **Owner:** {{FILL: role of the person who uses the result}}
- **Risk level:** {{FILL: R1 / R2 / R3-preparation-only}}, because {{FILL: one line, see _builder/SAFETY.md}}
- **Language of the output:** {{FILL: Dutch / English}}

## In one sentence
When {{FILL}} arrives, the pipeline produces {{FILL}}, so that {{FILL}}.

## Input
{{FILL: what, file format, who provides it, how often, how many; personal or confidential data in it}}

## Output
{{FILL: what the human gets, required sections, length, tone}}

## Folder flow
```
{{FILL: the folder diagram}}
```

## Steps
| Step | Agent | One job | May change | May never change |
|---|---|---|---|---|
{{FILL: one row per agent}}

## Hard rules (never)
{{FILL: numbered list}}

## Stop and escalate when
{{FILL: numbered list}}

## Guardrails built in
| ID | Where |
|---|---|
{{FILL: G# and the file that implements it}}

## Schedule
{{FILL}}

## Assumptions (please check)
{{FILL: ASSUMPTION: ... per line, or "None."}}

## What this pipeline does NOT protect against
{{FILL: honest list, e.g. errors in the input itself, judgement calls, confidential data the human puts in by mistake}}

## Change log
| Version | Date | Change |
|---|---|---|
| 1.0 | {{FILL: date}} | First version |
