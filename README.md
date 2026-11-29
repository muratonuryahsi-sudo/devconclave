<div align="center">

# 🗳️ devconclave

**A small conclave of AI models that reviews, builds and plans your software – and only calls as many members as the task really needs.**

[![Claude Code Plugin](https://img.shields.io/badge/Claude_Code-plugin-D97757?style=for-the-badge&logo=anthropic&logoColor=white)](https://docs.claude.com/en/docs/claude-code)
[![Status](https://img.shields.io/badge/status-early_design-F2C94C?style=for-the-badge)](docs/design.md)
[![License: MIT](https://img.shields.io/badge/license-MIT-2F80ED?style=for-the-badge)](LICENSE)

[Why](#-why) · [Skills](#-three-skills) · [How it works](#%EF%B8%8F-how-it-works) · [Model tiers](#%EF%B8%8F-model-tiers) · [Setup](#-setup) · [Roadmap](#%EF%B8%8F-roadmap)

</div>

---

> [!NOTE]
> devconclave is in its **design phase**. The concept is written down in [`docs/design.md`](docs/design.md) (German for now). Code follows step by step – see the [roadmap](#%EF%B8%8F-roadmap).

## 💡 Why

Multi-agent setups are great for quality and terrible for your usage limits. Running a full "spec → architect → coder → tester → QA → security → DevOps" pipeline for a typo burns tokens for nothing.

devconclave takes the useful parts of a team of agents and drops the rest:

- **Right-sized:** a one-line fix gets one agent. A new feature gets a spec, your approval, tests first and an independent review.
- **A real second opinion:** reviews and critique come from a model of a *different provider* than the one that wrote the code.
- **Your subscriptions, not an API bill:** it drives the CLIs you already pay for (Claude Code, Gemini/Antigravity, Codex, Copilot).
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

## 🔒 Safety by design

- External CLIs run in an **empty temp folder** and only see the bundle devconclave hands them – never your repository.
- Paths listed under `blocked` never leave your machine.
- Budgets are counted in **calls and rounds**, because subscription CLIs don't always report tokens.
- Nothing is merged or deployed automatically. Ever.

## 🚀 Setup

> [!IMPORTANT]
> Not installable yet. This is how it will work.

```text
/plugin marketplace add muratonuryahsi-sudo/devconclave
/plugin install devconclave
```

Then add a `.devconclave.yaml` to your project:

```yaml
language: en                  # language for everything you read
platform: github              # jira | github | markdown
tickets: copy                 # copy (text to paste) | create
tiers:
  strong:      [claude:opus]
  cheap:       [claude:sonnet, gemini:flash]
  independent: [gemini:argon, codex:sol]
tests: "pytest"
blocked:
  - "**/.env"
  - "data/confidential/**"
budget:
  max_rounds: 3
  max_external_calls: 4
  timeout_seconds: 180
```

## 🗺️ Roadmap

- [x] Design and model research
- [ ] Provider layer with isolation and fallback
- [ ] `review`
- [ ] `develop` (small → normal → large)
- [ ] `sprint-plan` with context, poker and capacity scripts
- [ ] Real-world test: token use with vs. without devconclave
- [ ] English design doc, Codex variant via `AGENTS.md`

## 📄 License

[MIT](LICENSE) – use it, fork it, improve it.
