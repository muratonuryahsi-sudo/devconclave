<div align="center">

# 🗳️ devconclave

**A small conclave of AI models that reviews, builds and plans your software – and only calls as many members as the task really needs.**

[![Claude Code Plugin](https://img.shields.io/badge/Claude_Code-plugin-D97757?style=for-the-badge&logo=anthropic&logoColor=white)](https://docs.claude.com/en/docs/claude-code)
[![Status](https://img.shields.io/badge/status-beta-F2C94C?style=for-the-badge)](docs/design.md)
[![License: MIT](https://img.shields.io/badge/license-MIT-2F80ED?style=for-the-badge)](LICENSE)

[Why](#-why) · [Skills](#-three-skills) · [How it works](#%EF%B8%8F-how-it-works) · [Model tiers](#%EF%B8%8F-model-tiers) · [Setup](#-setup) · [Roadmap](#%EF%B8%8F-roadmap)

</div>

---

> [!NOTE]
> **Beta.** All three skills work and were tested with Claude Code, GitHub Copilot CLI and Antigravity. Expect rough edges – the design is in [`docs/design.md`](docs/design.md), measured costs in [`docs/benchmark.md`](docs/benchmark.md).

## 💡 Why

Multi-agent setups are great for quality and terrible for your usage limits. Running a full "spec → architect → coder → tester → QA → security → DevOps" pipeline for a typo burns tokens for nothing.

devconclave takes the useful parts of a team of agents and drops the rest:

- **Right-sized:** a one-line fix gets one agent. A new feature gets a spec, your approval, tests first and an independent review.
- **A real second opinion:** reviews and critique come from a model of a *different provider* than the one that wrote the code.
- **Your subscriptions first:** it drives the CLIs you already pay for (Claude Code, Antigravity, Codex, Copilot) – and any other model through an OpenAI-compatible API or a CLI template.
- **Scripts where scripts suffice:** running tests, collecting context and capacity math are code, not prompts.

## 🧩 Three skills

<table>
<tr>
<td width="33%" valign="top">

### 🔍 `review`
Check a pull request against its ticket.

- runs the tests / reads CI
- independent model reviews the diff
- findings ranked by severity
- **comments only, never edits**

</td>
<td width="33%" valign="top">

### 🛠️ `develop`
Implement a ticket, issue or prompt.

- triage: small · normal · large
- short spec → **your approval**
- tests first, then code
- max. 3 fix rounds, then you decide

</td>
<td width="33%" valign="top">

### 🗓️ `sprint-plan`
Plan the next sprint.

- stories with acceptance criteria
- critique by other models
- blind planning poker
- deadlines spread over the sprint

</td>
</tr>
</table>

## ⚙️ How it works

### `develop` – effort grows with the task

```mermaid
flowchart LR
    T([Ticket / Issue / Prompt]) --> R{Triage}
    R -- small --> S[One agent<br/>test → code]
    R -- normal --> N1[Short spec]
    R -- large --> L1[Spec + architecture]
    N1 --> G1{{You approve}}
    L1 --> G1
    G1 --> TS[Tests first<br/>fresh context]
    TS --> C[Code]
    C --> Q{Tests green?}
    Q -- "no, max 3×" --> C
    Q -- yes --> RV[Independent review]
    S --> PR
    RV --> PR([Pull request])
    PR --> G2{{You merge}}
```

### `sprint-plan` – a small parliament

```mermaid
flowchart LR
    B[Briefing<br/>script] --> D[Draft<br/>strong model]
    D --> K[Critique<br/>2 other models]
    K --> D2[Revised draft]
    D2 --> P[Blind poker<br/>all models]
    P --> CAP[Capacity & deadlines<br/>script]
    CAP --> G{{You approve}}
    G --> J([Tickets: copy or create])
```

> [!TIP]
> Working in a team? AI estimates are shown **after** the team has voted, so they don't anchor anyone. A big gap between team and models usually means the ticket is unclear.

## 🎚️ Model tiers

Roles are bound to **tiers**, not to model names. You decide which of your models fill each tier.

| Tier | Used for | Example models |
|---|---|---|
| 🧠 **strong** | spec, architecture, sprint draft | Claude Opus · Gemini Argon / Carbon · GPT Astra |
| ⚡ **cheap** | coding from a clear plan, triage, summaries | Claude Sonnet / Haiku · Gemini Flash · GPT Sol / Luna |
| 🧭 **independent** | review, critique, poker | any model from a *different* provider |

Only one subscription? Then *independent* falls back to the same model with a **fresh context** that sees nothing but the spec and the diff.

## 📊 Honest numbers

A first benchmark against plain Claude Code (same model, n = 1) is in [docs/benchmark.md](docs/benchmark.md). Short version: devconclave costs **more** than a single prompt (+30 % for a review, ~3× for a ticket). In return the independent review made the implemented code clearly more robust (5/5 vs 1/5 extra edge cases). Use it where mistakes are expensive, not for chores.

## 🔒 Safety by design

- External CLIs run in an **empty temp folder** and only see the bundle devconclave hands them – never your repository.
- Paths listed under `blocked` (plus `.env`, keys and `.git`) never leave your machine. File contents are marked as untrusted data for the model.
- Budgets are counted in **calls and rounds**, because subscription CLIs don't always report tokens.
- Working files (bundles, specs, budgets, logs) live in `.devconclave/` in your project, which ignores itself – nothing to add to your `.gitignore`.
- Nothing is merged or deployed automatically. Ever.

## 🚀 Setup

devconclave works with **any agent that reads `SKILL.md`** and with **any model** – you do not need Claude.

### 1. Install for your agent

| Your agent | Install | Tested |
|---|---|---|
| **Claude Code** | `/plugin install devconclave --marketplace muratonuryahsi-sudo/devconclave` | ✅ |
| **GitHub Copilot CLI** | `python3 install.py` – then start Copilot with `--add-dir ~/.devconclave` | ✅ |
| **Antigravity (agy)** | `python3 install.py` | ✅ |
| **Codex, Cursor, VS Code, OpenCode** | `python3 install.py` (skills go to `~/.agents/skills`) | ⏳ |

`install.py` (clone this repo first) copies the scripts to `~/.devconclave` and the skills – named `devconclave-review`, `devconclave-develop`, `devconclave-sprint-plan` – into every agent folder it finds. `--dry-run` shows what it would do, `--uninstall` removes exactly what it installed. Agents without subagents do the test-writer/implementer steps themselves.

<details><summary>Older Claude Code versions</summary>

```text
/plugin marketplace add muratonuryahsi-sudo/devconclave
/plugin install devconclave
```
</details>

**Updating:** `claude plugin marketplace update devconclave` and then `claude plugin update devconclave`. Updates arrive when the plugin version changes; with `install.py` just run it again.

### 2. Tell it which models you have

Copy [`config.example.toml`](config.example.toml) to `.devconclave.toml` in your project and map the tiers:

```toml
blocked = ["data/confidential/**"]   # secrets like .env and keys are always blocked

[tiers]
strong      = ["claude:opus"]
cheap       = ["claude:sonnet", "gemini:gemini-3.8-flash-medium"]
independent = ["gemini:gemini-4-hydrogen-high", "copilot:auto"]
```

Built in: `claude`, `gemini` (via `agy`), `codex`, `copilot` – they use your **subscriptions**. Anything else you add yourself:

| You have | Provider type | Cost |
|---|---|---|
| DeepSeek, Grok (xAI), Mistral, OpenRouter, Groq … | `type = "openai"` (any OpenAI-compatible API) | 💸 **pay per call** with an API key |
| Ollama or LM Studio on your machine | `type = "openai"`, `base_url = "http://localhost:…"` | free, runs locally |
| Any other CLI (Qwen Code, OpenCode, …) | `type = "command"` with a `{prompt}` template | depends on the tool |

```toml
[providers.deepseek]
type = "openai"
base_url = "https://api.deepseek.com/v1"
api_key_env = "DEEPSEEK_API_KEY"     # the key itself stays in your environment, never in the file

[tiers]
strong = ["deepseek:deepseek-reasoner"]
cheap = ["deepseek:deepseek-chat"]
independent = ["deepseek:deepseek-chat"]
```

> [!WARNING]
> API providers bill **every call**. devconclave counts calls per ticket (`max_external_calls`) and stops to ask you, and logs token counts to `.devconclave/calls.csv` – check your provider's dashboard anyway.

**Only one provider?** Put it in every tier. `independent` then means the same model with a fresh context that sees nothing but the spec and the diff – weaker than a second provider, still a useful second look.

### Tips for smooth use

- **Give your agent ticket access.** With a Jira or GitHub issue tool, `review` checks the ticket's acceptance criteria and its comments; without it, the report says it reviewed without ticket criteria.
- **Earlier PR discussion is included.** Reviews, comments and inline notes already on the PR go into the bundle, so points that were decided or postponed are not reported again.
- **Pick the session model by size.** Your agent's own model does the main review. For PRs up to a few hundred lines a mid-size model (e.g. Claude Sonnet) is usually enough; a 250-line PR with Claude Opus cost about $1.40 at list price.
- **Respect your project's data rules.** Only list providers in `independent` that may see your code. Real customer data belongs in `blocked`.
- **Keep the config private if it is personal:** add `.devconclave.toml` to `.git/info/exclude` instead of committing it.
- **Copilot CLI:** start it with `--add-dir ~/.devconclave`, otherwise it cannot run the scripts.

### Review a pull request

```text
/devconclave:review 12          # a PR
/devconclave:review             # current branch vs main
```

`context.py` builds a small bundle (diff without lockfiles and secrets, PR text, linked issues, CI status), a model of another provider reviews it, Claude reviews with full repo access, then every outside finding is checked against the code before you see it. Comments only – nothing is posted or changed unless you ask.

### Plan a sprint

```text
/devconclave:sprint-plan
```

Give it the end goal, the next sprint goal, dates and team hours. It drafts stories with acceptance criteria, lets two models of other providers critique the draft, runs a blind planning poker (one call per model for all stories), and `sprint.py` checks capacity against your velocity and spreads deadlines – outside deliveries early, nothing on the last day. It stops for your decision; tickets are only created if you want that.

### Implement a ticket

```text
/devconclave:develop PROJ-42
/devconclave:develop "Add a slugify helper. Acceptance criteria: ..."
```

`triage.py` sizes the ticket by rules (story points, migrations, security, new interfaces). Small tasks are done directly. Normal and large ones get a spec, stop for your approval, then a `test-writer` agent writes failing tests from the spec, an `implementer` agent makes them pass (max. 3 rounds, counted by `checks.py`), and the diff gets an independent review before the PR. You merge.

### Provider layer

`scripts/providers.py` is the single gateway to other models. Skills call it like this:

```bash
python3 scripts/providers.py --tier independent --task task.md --file src/app.py --ticket PROJ-42
```

It builds a self-contained prompt, runs the CLI in an empty temp folder, falls back to the next model on errors or timeouts, counts calls per ticket and logs everything to `.devconclave/calls.csv`. No dependencies beyond Python 3.11+.

| Provider | CLI | Tested |
|---|---|---|
| Claude | `claude -p` (no tools) | ✅ |
| Gemini | `agy -p --sandbox` | ✅ |
| OpenAI | `codex exec --sandbox read-only` | ⏳ not yet |
| Copilot | `copilot -p` (no tools, found in the desktop app too) | ✅ |

## 🗺️ Roadmap

- [x] Design and model research
- [x] Provider layer with isolation, fallback and per-ticket budget
- [x] `review` – your own review plus an independent model, findings verified and merged
- [x] `develop` – rule-based triage, spec + approval, tests first (own agent), implementer agent, max. 3 fix rounds, independent review
- [x] `sprint-plan` – draft, critique by two other models, blind poker, capacity check and spread deadlines (`sprint.py`)
- [x] Real-world test: token use with vs. without devconclave – see [benchmark](docs/benchmark.md)
- [x] Any agent (`SKILL.md` + `install.py`) and any model (OpenAI-compatible APIs, any CLI)
- [x] English design doc ([docs/design.md](docs/design.md))

## 📄 License

[MIT](LICENSE) – use it, fork it, improve it.
