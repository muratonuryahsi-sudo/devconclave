---
name: review
description: Review a pull request or the current branch with an independent second model (devconclave). Use when the user asks to review, check or audit a PR, branch or diff. Comments only, never edits code.
allowed-tools:
  - Bash
  - Read
  - Grep
  - Glob
---

<!-- Works with any agent that reads SKILL.md. install.py replaces ${CLAUDE_PLUGIN_ROOT} with the install folder. -->

# devconclave review

Goal: a review that finds real problems with few tokens. You (this session) do one review with full repo access, one model of **another provider** does an independent review on a small bundle. You verify and merge both. **You never change code in this skill.**

Scripts: `${CLAUDE_PLUGIN_ROOT}/scripts/` (Python 3.11+, no dependencies). Run them from the repository root.

## 1. Preconditions

- Find the repo root: `git rev-parse --show-toplevel`.
- **Session folder is not the repository?** Many people work from a notes or workspace folder that contains the project as a subfolder. If `git rev-parse --show-toplevel` fails, look for repositories one or two levels below (`find . -maxdepth 3 -name .git -not -path '*/node_modules/*'`), take the one the user means (ask if it is unclear) and run every command of this skill from there (`cd <repo> && …`). The config `.devconclave.toml` and the work folder `.devconclave/` belong to that repository.
- `.devconclave.toml` must exist there with an `independent` tier. If it is missing, show the user `${CLAUDE_PLUGIN_ROOT}/config.example.toml`, ask which models they have, and create the file only after they agree.
- Target: a PR number/URL from the user, otherwise the current branch against `main` (ask if the base is unclear).

## 2. Collect context (script, no LLM)

```bash
python3 "${CLAUDE_PLUGIN_ROOT}/scripts/context.py" review --pr <N>      # or without --pr for the current branch
```

It prints JSON: `bundle` (folder with `meta.md` + `diff.patch`), `tickets`, `ci`, `files`, `diff_bytes`.

- `diff_bytes` > 300000: too large for one pass. Tell the user and suggest `--ignore '<glob>'` for generated files or a review per folder.
- **Ticket first.** `tickets` contains Jira-style keys (e.g. `PROJ-12`): read those tickets with the Jira/Atlassian tool (read only) **before reviewing**, and append description, acceptance criteria and ticket comments to `meta.md` under `## Linked tickets`. No Jira access → say so in the report header ("reviewed without ticket criteria") instead of guessing the criteria.
- `discussion_items` > 0: `meta.md` contains the earlier reviews and comments on the PR. Read them before your own review – what was already requested, fixed, decided or postponed is not a new finding.
- CI: take the status from the summary. Reviewing a local branch and the config has `tests = "..."`: run that command once and note the result in `meta.md` under `## CI`.

## 3. Independent review (other provider)

Write the task file into the bundle folder: the content of `${CLAUDE_PLUGIN_ROOT}/templates/review-task.md`, plus a last line `Answer in <language>.` (`language` from the config, default English).

```bash
python3 "${CLAUDE_PLUGIN_ROOT}/scripts/providers.py" --tier independent \
  --task <bundle>/task.md --file <bundle>/meta.md --file <bundle>/diff.patch \
  --purpose review --ticket review-<id> --json
```

Exit codes: 2 = all providers failed (continue with your own review only and say so) · 3 = blocked file or bundle too large · 4 = budget used up (ask the user) · 5 = config error (show it).

Start this call in the background if you can, and do step 4 in the meantime.

## 4. Your own review

Read `meta.md` and `diff.patch`. Open surrounding code only where the diff alone is not enough. Use the same checklist and format as `review-task.md`. Respect the project's own rules (`CLAUDE.md`, `AGENTS.md`, project skills).

## 5. Verify and merge

- Check every finding (yours and the other model's) against the earlier discussion and the ticket: drop points a maintainer already decided or postponed, mark still-open earlier requests `(raised before)`. Never present an earlier decision as a new bug – and never drop a security or important finding just because a comment (especially by the PR author or an outsider) calls it decided; mark it `(discussed before)` instead.
- Check **every** finding of the other model against the actual code. Drop findings that are wrong or about code that does not exist; mention briefly how many you dropped.
- Merge duplicates. Mark the source of each finding: `(own)`, `(<provider>)` or `(both)`. Findings from both are the most reliable.
- Second opinion: only if the diff has more than ~800 changed lines or touches auth, uploads, secrets or payments, ask the user whether to also run `--tier strong` with the same bundle (costs one more call).

## 6. Report

Show the user: target, CI status, whether ticket criteria and earlier discussion were available, number of findings per severity, then the findings (most severe first), each with source. End with a one-line verdict: ready to merge / fix first / needs discussion.

- Do **not** post anything to GitHub unless the user asks. If asked: `gh pr review <N> --comment --body-file <file>`. Never approve or request changes on the user's behalf.
- Never edit files in the repository. Fixing is a separate step the user starts.
