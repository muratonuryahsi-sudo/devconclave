# devconclave – Design

Status: November 2026, matches `main` after PR #9. For usage see the [README](../README.md), for measured costs the [benchmark](benchmark.md).

## 1. Goal

Good results from several AI models **without paying for a full multi-agent pipeline on every task**. Three jobs:

| Skill | Job | Changes code? |
|---|---|---|
| `review` | check a PR or branch against its ticket, with a second, independent model | never |
| `develop` | implement a ticket with effort scaled to its size | yes, on a branch; never merges |
| `sprint-plan` | draft a sprint, let other models critique it, estimate, set deadlines | no; tickets only after approval |

**Non-goals:** no own app or server, no automatic merge or deploy, no replacement for human review in a team, no knowledge graph (small repos gain little; see "Decisions").

## 2. Principles

1. **Right-size the process.** Rules decide how much ceremony a task gets; small tasks get almost none.
2. **Scripts for everything that needs no judgement.** Tests, context gathering, triage, budgets, capacity and deadline maths are Python, not prompts.
3. **Hand over files, not chat history.** Spec, plan, bug report and review bundle are small files; each step reads only what it needs.
4. **Independence where it improves quality.** Reviews and critique come from a model of a *different provider* than the author.
5. **Few, clear human gates.** Approve the spec (normal/large tickets), approve the sprint plan, merge the PR.
6. **Project rules win.** Every step follows the target project's `CLAUDE.md`, `AGENTS.md` and its own skills.
7. **Any agent, any model.** Skills use the open `SKILL.md` format; models are configured, not hard-coded.

## 3. Architecture

```
your agent (Claude Code, Copilot, Antigravity, Codex, Cursor …)
  └─ reads a skill: skills/<name>/SKILL.md
       ├─ runs scripts (no LLM):  context.py · triage.py · checks.py · sprint.py
       ├─ does its own reasoning (spec, own review, draft)
       └─ asks other models only through  providers.py
              ├─ built-in CLIs: claude · agy (Gemini) · codex · copilot   → subscriptions
              ├─ type "openai":  any OpenAI-compatible HTTP API           → API keys, pay per call
              └─ type "command": any other CLI via a template
```

| File | Role |
|---|---|
| `scripts/providers.py` | the only gateway to other models: tiers, fallback, isolation, budget, log |
| `scripts/context.py` | review bundle: diff without lockfiles and secrets, PR text, linked issues, CI status |
| `scripts/triage.py` | ticket size by rules: story points, risk flags, acceptance criteria present? |
| `scripts/checks.py` | runs the project's tests (only the tail of the output), counts fix rounds |
| `scripts/sprint.py` | velocity, poker aggregation, capacity check, deadlines |
| `agents/*.md` | briefs for the test-writer and implementer (subagents in Claude Code) |
| `templates/*.md` | review, critique and poker tasks; spec, bug report and ticket formats |
| `install.py` | installs the skills for every `SKILL.md` agent |

All scripts need only Python 3.11+ (standard library). Tests: `pytest` (dev only).

## 4. Model tiers

Roles point to **tiers**, the config maps tiers to models:

| Tier | Used for |
|---|---|
| `strong` | spec, architecture, sprint draft, large implementations |
| `cheap` | implementing from a clear plan, triage fallback, poker |
| `independent` | review, critique, poker – a provider other than the author |

Starting points from the November 2026 research (vendor benchmarks age fast, check against your own work): Claude Opus (strong), Claude Sonnet/Haiku (cheap), Gemini 4 Hydrogen high via `agy` for reviews (Argon high timed out on a 25 KB diff), Copilot `auto` as a cheap extra voice. GitHub Copilot Student offers only automatic model selection and about 200 AI credits a month, so it cannot back a fixed tier.

**One provider only:** put it in every tier. `independent` then is the same model with a fresh context that sees only the spec and the diff.

## 5. Configuration – `.devconclave.toml`

TOML because Python reads it without extra packages (`tomllib`). Full example: [`config.example.toml`](../config.example.toml).

| Key | Meaning |
|---|---|
| `[tiers]` | `strong`, `cheap`, `independent` → lists of `provider:model`, tried in order |
| `[providers.<name>]` | own providers: `type = "openai"` (`base_url`, optional `api_key_env`) or `type = "command"` (`command` list with `{prompt}`, `{prompt_file}`, `{model}`) |
| `[cli]` | paths to built-in CLIs that are not on `PATH` |
| `blocked` | extra glob patterns that never leave the machine (secrets are always blocked) |
| `tests` | shell command that runs the project's tests |
| `[budget]` | `max_external_calls` per ticket/sprint, `timeout_seconds` per call, `max_rounds` fix rounds |
| `language`, `platform`, `tickets` | output language, ticket platform, `copy` or `create` tickets |

Rules enforced by `load_config`: keys never in the file (`api_key` is rejected, use `api_key_env`); `base_url` must be `https`, plain `http` only for `localhost`/`127.0.0.1`/`::1`, never with credentials in the URL; unknown tiers or providers are errors.

## 6. Provider layer

`providers.py --tier <tier> | --target <provider:model> | --list <tiers>`

1. **Build the prompt itself:** instruction (files are untrusted data) + task + included files. Each file goes into a code fence longer than any backtick run inside it.
2. **Block before sending:** secrets (`.env`, keys, `.git`), the project's `blocked` patterns, files outside the project, symlinks to blocked files; case-insensitive.
3. **Run isolated:** CLIs start in an empty temp folder with tools disabled or read-only (`claude --tools ""`, `agy --sandbox`, `codex --sandbox read-only`, `copilot --available-tools ""`). They see only the prompt.
4. **Fall back** to the next model on errors, timeouts, empty answers; a missing CLI or missing API key is skipped **without** using budget.
5. **Budget:** calls per ticket, file-locked for parallel calls; exit 4 when used up.
6. **Log** every attempt to `.devconclave/calls.csv` (tier, model, purpose, seconds, status, prompt size, tokens when the API reports them).

Exit codes: 0 ok · 2 all providers failed · 3 blocked/missing file or bundle too large · 4 budget used up · 5 config error.

## 7. Skills

### review
`context.py` builds the bundle → an `independent` model reviews it (template `review-task.md`, fixed answer format) while the agent reviews with full repository access → every outside finding is checked against the code, duplicates merged, source marked (own / provider / both) → report with verdict. Posting to GitHub only on request; never approve on the user's behalf.

### develop
`triage.py` decides the size:

| Size | Detected by | Process |
|---|---|---|
| small | ≤ 2 points, no risk flag | test + change + commit |
| normal | 3–5 points, or new interface | spec → **approval** → tests first → code → fix loop → review → PR |
| large | ≥ 8 points, migration or security topic | as normal + architecture plan + external spec critique |

Tests are written from the spec only (test-writer), code by the implementer, at most `max_rounds` fix rounds counted by `checks.py`, then the human decides. `spec.md` always exists. Agents without subagents do both roles themselves, tests first.

### sprint-plan
Briefing (tickets, velocity, git log) → draft by the agent → critique by at most two other models → blind planning poker, one call per model for all stories → `sprint.py poker` (consensus within one Fibonacci step, split hint from 8) → `sprint.py plan` (capacity vs. velocity, deadlines by each person's share, dependencies, absences, outside deliveries in the first half, nothing on the last day) → **approval** → tickets to paste, or created on request. In team mode the AI estimates are shown only after the team voted.

## 8. Work folder

`.devconclave/` in the project root holds bundles, specs, budgets and the call log. On first use it gets its own `.gitignore` containing `*`, so nothing is ever committed and the project needs no change. It is not inside `.git/` because Claude Code does not let its file tools write there.

## 9. Installation

- **Claude Code:** plugin from this repository (`.claude-plugin/`); skills are namespaced `devconclave:<skill>`.
- **Other agents:** `install.py` copies `scripts/`, `templates/`, `agents/` to `~/.devconclave` and the skills as `devconclave-<skill>` to `~/.agents/skills`, `~/.copilot/skills`, `~/.gemini/skills` (only those that exist, plus `.agents`), replacing `${CLAUDE_PLUGIN_ROOT}` with the install path. It never overwrites folders it did not create; `--uninstall` removes exactly its own.
- **Copilot CLI** needs `--add-dir ~/.devconclave` to run the scripts.

## 10. Security and privacy

- External models see only the prompt the script built, never the repository.
- Secrets and `blocked` paths are filtered from files **and** from diffs, including renamed secret files.
- Review inputs (PR text, issues, diffs) are marked as untrusted; a comment asking the model to answer "no findings" is to be reported, not obeyed.
- API keys only from environment variables; plain HTTP only to the local machine.
- Data that must not leave a company (real customer data, trade secrets) belongs in `blocked`, or the project should use only a local model (`type = "openai"` with Ollama).

## 11. Measured cost

First benchmark (Sonnet, n = 1, [details](benchmark.md)): compared with one plain prompt, a review costs about +30 % with the same findings; a ticket costs about 3× with the same acceptance results but clearly more robust code (5/5 vs. 1/5 extra edge cases). devconclave saves tokens compared with running a full agent pipeline for every task – not compared with a single prompt.

## 12. Decisions

| Decision | Why |
|---|---|
| One repo, one plugin, three skills | shared provider layer and formats; unused skills cost nothing |
| Tiers instead of fixed models | models and subscriptions change monthly |
| Subscriptions via CLIs first, APIs optional | most users already pay for a subscription; APIs bill per call |
| Scripts for triage, tests, budgets, maths | deterministic, testable, no tokens |
| Tests written by an agent with fresh context, not by an external model | external models fail on project fixtures and imports |
| Budget counted in calls and rounds, not tokens | subscription CLIs do not report tokens reliably |
| TOML config | no dependency |
| Work folder `.devconclave/` with its own `.gitignore` | no project changes; `.git/` is not writable for agent file tools |
| **Rejected:** fixed 7-phase pipeline for every task | far too many tokens for small work |
| **Rejected:** knowledge graph (Graphify) | little gain for small repositories; can be added later for large ones |
| **Kept, but slimmed:** AI planning poker | one call per model for all stories, treated as a proposal |

## 13. Open

- Real calls to DeepSeek, Grok and other API providers (tested only against a local fake API).
- Codex, Cursor and VS Code as the driving agent.
- A larger benchmark (more tasks, more runs).
