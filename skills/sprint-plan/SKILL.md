---
name: sprint-plan
description: Plan the next sprint with devconclave - stories with acceptance criteria, critique by models of other providers, blind planning poker, capacity check and deadlines spread over the sprint. Use when the user wants to plan a sprint, write sprint tickets or estimate stories.
---

<!-- Works with any agent that reads SKILL.md. install.py replaces ${CLAUDE_PLUGIN_ROOT} with the install folder. -->

# devconclave sprint-plan

Goal: a sprint plan a small team can actually finish – good tickets, honest estimates, deadlines nobody has to wait for. Models discuss, scripts do the maths, **the human decides**.

Scripts: `${CLAUDE_PLUGIN_ROOT}/scripts/` · Templates: `${CLAUDE_PLUGIN_ROOT}/templates/`.
Work folder: `.devconclave/sprint-<name>/` in the project root (never committed, it has its own `.gitignore`).

## 1. Input – ask only for what is missing

**Session folder is not the repository?** Many people work from a notes or workspace folder that contains the project as a subfolder. If `git rev-parse --show-toplevel` fails, look for repositories one or two levels below (`find . -maxdepth 3 -name .git -not -path '*/node_modules/*'`), take the one the user means (ask if it is unclear) and run every command of this skill from there (`cd <repo> && …`). The config `.devconclave.toml` and the work folder `.devconclave/` belong to that repository.

- End goal / vision, the next sprint goal, sprint name, start and end date.
- Team: names, hours per week in this sprint, absences. External parties the team depends on.
- Project rules (`CLAUDE.md`, team agreements): Definition of Ready/Done, ticket language, platform, who creates tickets.
- Mode: **solo** (model estimates count) or **team** (the team estimates first, models only afterwards – see step 5).

## 2. Context (no LLM thinking yet)

- Collect open and recently finished tickets: Jira via the Jira/Atlassian tool (read only), GitHub via `gh issue list --state all --limit 100 --json number,title,state,labels,milestone,closedAt`. Write them normalized to `<work>/backlog.json`:
  `{"items": [{"key", "title", "points", "status": "done|open", "sprint"}]}` – sprints in chronological order.
- `python3 "${CLAUDE_PLUGIN_ROOT}/scripts/sprint.py" velocity --backlog <work>/backlog.json`
- `git log --since=<last sprint start> --oneline | head -50` for what really happened.
- Write `<work>/briefing.md`, at most two pages: end goal, sprint goal, team and hours, velocity, open tickets that matter, external dependencies, team agreements.

## 3. Draft (you, strong model)

Write `<work>/draft.md`: stories in the format of `templates/ticket.md`, without points and dates yet. Reuse open tickets where they fit; mark new ones `NEW-1`, `NEW-2`, …. Small stories (ideally ≤ 5 points), testable criteria, dependencies explicit, a fair split between people, nobody waiting on somebody else's last-day delivery.

## 4. Parliament (two other models, anonymous)

Get the voters with
`python3 "${CLAUDE_PLUGIN_ROOT}/scripts/providers.py" --list independent` and call at most two of them **in parallel**:

```bash
python3 "${CLAUDE_PLUGIN_ROOT}/scripts/providers.py" --target <provider:model> \
  --task "${CLAUDE_PLUGIN_ROOT}/templates/sprint-critique-task.md" \
  --file <work>/briefing.md --file <work>/draft.md --purpose sprint-critique --ticket sprint-<name> --json
```

Revise the draft. For every point you reject, write one line why (`<work>/critique-log.md`). Points both critics raise weigh most.

## 5. Planning poker (blind, parallel)

- Write `<work>/poker-input.md`: reference story (= 1 point) and 3–6 finished stories with their real points from `backlog.json`, then the stories to estimate – **key, title and acceptance criteria only**.
- Voters: `providers.py --list cheap,independent` (at most 3). One call per voter, all stories at once:
  `providers.py --target <voter> --task "${CLAUDE_PLUGIN_ROOT}/templates/poker-task.md" --file <work>/poker-input.md --purpose poker --ticket sprint-<name> --json > <work>/poker-<n>.json`
- `python3 "${CLAUDE_PLUGIN_ROOT}/scripts/sprint.py" poker <work>/poker-*.json`
  - `consensus` → that value.
  - no consensus → one short reasoning round only for those stories (ask the lowest and highest voter for one sentence each), then decide or leave it to the human.
  - `split_hint` → propose a split.
- **Team mode:** ask the team for their estimates **first** and show the model values only afterwards. A big gap between team and models means the story is unclear – sharpen it (Definition of Ready), do not average.

## 6. Capacity and deadlines (script)

Write `<work>/draft.json` (sprint, team with hours and absences, stories with points, assignee, `depends_on`, `external`) and run

```bash
python3 "${CLAUDE_PLUGIN_ROOT}/scripts/sprint.py" plan <work>/draft.json --backlog <work>/backlog.json
```

Over capacity → propose what to drop or split, never squeeze. Take over the computed due dates; every warning goes to the human.

## 7. Approval – stop here

Show compactly: sprint goal, stories (key, title, points, assignee, due), total vs. velocity, warnings, disputed estimates, critique you rejected. Wait for the human's decision; apply changes and show again.

## 8. Tickets

- Config `tickets = "copy"` (default) or the project says humans create tickets: give the final ticket texts ready to paste plus short click steps for the platform. Do not write to Jira or GitHub.
- `tickets = "create"` and the user confirms once more: create them (`gh issue create …` or the Jira tool) with points, assignee and due date, then list the created keys.

## Rules

- Every external call carries `--ticket sprint-<name>` so the budget counts it (2 critics + 3 voters = 5 calls: set `max_external_calls` to at least 6 for sprint planning).

- Never create or change tickets before step 7 approval.
- Models estimate complexity, not hours. Story points stay in the points field, not in the text.
- No product-specific rules in tickets unless the project asks; keep criteria general and testable.
- At most 2 critics and 3 poker voters per sprint – that is the whole token budget.
