---
name: develop
description: Implement a ticket, GitHub issue or free prompt with devconclave - effort scaled to the task (small, normal, large), spec and approval before code, tests first, independent review, pull request. Use when the user asks to implement, build or fix a ticket or issue.
---

<!-- Works with any agent that reads SKILL.md. install.py replaces ${CLAUDE_PLUGIN_ROOT} with the install folder. -->

# devconclave develop

Goal: as much process as the task needs, not more. Rules and scripts decide the size; humans approve at two points (spec, merge). Hand work to subagents through **files**, not long messages, and keep their answers short.

Scripts: `${CLAUDE_PLUGIN_ROOT}/scripts/`. Templates: `${CLAUDE_PLUGIN_ROOT}/templates/`. Agent briefs: `${CLAUDE_PLUGIN_ROOT}/agents/test-writer.md` and `implementer.md` (in Claude Code available as subagents `devconclave:test-writer` / `devconclave:implementer`).

**Agents without subagents** (Codex, Copilot, Antigravity, Cursor …): wherever this skill says "start the test-writer/implementer", read that brief and do the step yourself, in the same order. For tests first: write the tests before you open the files you are going to change, and commit them before you write code.
Work folder for this ticket: `.devconclave/<ticket>/` in the repository root (the scripts create `.devconclave/` with its own `.gitignore`, so nothing in it is ever committed).

## 0. Preconditions

- **Session folder is not the repository?** Many people work from a notes or workspace folder that contains the project as a subfolder. If `git rev-parse --show-toplevel` fails, look for repositories one or two levels below (`find . -maxdepth 3 -name .git -not -path '*/node_modules/*'`), take the one the user means (ask if it is unclear) and run every command of this skill from there (`cd <repo> && …`). The config `.devconclave.toml` and the work folder `.devconclave/` belong to that repository.
- Repo root, `.devconclave.toml` present (if not: show `config.example.toml`, create only after the user agrees). The config should have `tests = "..."`.
- Working tree clean (`git status --short`). If not, ask before going on.
- Follow the project's own rules first (`CLAUDE.md`, `AGENTS.md`, project skills): branch names, commit style, language, who merges.

## 1. Ticket

- Jira key and a Jira/Atlassian tool available → read the ticket (read only). GitHub issue → `gh issue view <n>`. Otherwise the user's prompt is the ticket; give it a short key like `task-<slug>`.
- Save title, description, acceptance criteria and story points as `ticket.md` in the work folder.

## 2. Triage (script)

```bash
python3 "${CLAUDE_PLUGIN_ROOT}/scripts/triage.py" --ticket-file <work>/ticket.md [--points <SP>]
```

Tell the user in one line: size, reasons, the steps you will take. The user may override the size; otherwise go on.

## 3. Small

Write a test (where it makes sense) and the change yourself, run `checks.py tests`, commit in the project's style. No subagents, no external calls. Then go to step 6.

## 4. Normal and large – up to approval

1. **Spec:** `<work>/spec.md` must always exist – the agents read it.
   - `spec` in the steps: write it from `templates/spec.md`. Short. Acceptance criteria must be testable.
   - `spec` not in the steps (the ticket already has criteria): copy goal and acceptance criteria from `ticket.md` into `spec.md` and add only the `Interface` section. Do not invent new requirements.
2. **Architecture** (large only): `<work>/plan.md` – data model, interfaces, error handling, security, files to touch. If it is a real decision with alternatives, propose an ADR in the project's format.
3. **Critique** (large only, one external call):
   `providers.py --tier independent --task <task> --file <work>/spec.md [--file <work>/plan.md] --ticket <ticket> --purpose spec-critique` with the task "Find gaps, contradictions and untestable criteria in this spec/plan. At most 7 points." Work in what is right; note what you rejected and why.
4. **Approval – stop here.** Show the user spec (and plan) compactly plus open questions. Do nothing else until the user approves in words. Changes requested → update, show again.

## 5. Normal and large – after approval

1. **Branch** from the base branch following the project's naming.
2. **Tests first:** start `devconclave:test-writer` with the paths to `spec.md`/`plan.md`, the test command and where tests live. If the config's `cheap` tier lists a Claude model, pass it as the agent's model. Then run
   `python3 "${CLAUDE_PLUGIN_ROOT}/scripts/checks.py" tests` – the new tests must fail. Commit the tests.
3. **Code:** start `devconclave:implementer` with spec, plan and test paths (large: use the `strong` tier's Claude model). Then `checks.py tests`.
4. **Fix loop** while tests fail:
   - `checks.py round <ticket>` – exit 4 means the round limit is reached: **stop**, show the user the rounds, the failing tests and your suspected cause, and let them decide.
   - Write `<work>/bugreport.md` from the template (shortest relevant output only).
   - Continue the **same** implementer agent (in Claude Code: SendMessage) with "Round n: read bugreport.md" – it keeps its context, which is cheaper than a new agent. If your agent cannot continue a subagent, start it again with spec, plan, tests and `bugreport.md`, or fix it yourself.
5. **Review** – run the scripts directly (do not invoke another skill):
   ```bash
   python3 "${CLAUDE_PLUGIN_ROOT}/scripts/context.py" review --base <base>
   ```
   Write `<bundle>/task.md` = `templates/review-task.md` + `Answer in <language>.`, then
   ```bash
   python3 "${CLAUDE_PLUGIN_ROOT}/scripts/providers.py" --tier independent --task <bundle>/task.md \
     --file <bundle>/meta.md --file <bundle>/diff.patch --purpose review --ticket <ticket> --json
   ```
   Meanwhile review the diff yourself. Check every external finding against the code and against `spec.md` (what the human approved), drop wrong ones and points the spec decided differently. Exit 2 (all providers failed) → say so in the report, do not skip silently.
   - Important findings → one more round: `checks.py round <ticket>` first (exit 4 → stop and hand over as in step 4), then the implementer fixes them, then `checks.py tests` again. Never commit with failing tests.
   - Nits → list them for the user.
6. **Commit and pull request** in the project's style. Never merge – that is the second human approval.

## 6. Report

In a few lines: size and why, steps done, fix rounds used, external calls (`.devconclave/calls.csv`), test result, review verdict, branch/PR link, anything left open.

## Rules

- No code before approval for normal/large tickets.
- Never change tests to make them pass; a wrong test goes back to the user.
- Never merge, never push to the base branch, never deploy.
- Release extras (rollback plan, monitoring) only when the change has a migration or deployment impact – then add a short section to the PR.
