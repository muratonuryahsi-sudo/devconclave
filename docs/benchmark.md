# Benchmark: devconclave vs. plain Claude Code

**Date:** 2026-11-29 · **Model:** Claude Sonnet 5.5 for every session · **Sample:** one run per case (n = 1) – a first signal, not a statistic.
Reproduce: `bench/run_bench.sh <workdir> sonnet`, grade develop runs with `bench/hidden_test_bench2.py`.

## Cases

| Case | Plain Claude | devconclave |
|---|---|---|
| **Review** – branch with 4 planted bugs against a ticket with 5 acceptance criteria | one prompt: "review this branch like a senior reviewer" | `/devconclave:review` (own review + Gemini 4 Hydrogen) |
| **Develop** – ticket "parse prices like `1.234,56 €`", 3 story points | one prompt: "implement with tests, commit, don't ask" | `/devconclave:develop` + one "Approved" turn |

## Results

| | Review plain | Review devconclave | Develop plain | Develop devconclave |
|---|---|---|---|---|
| Claude cost (list price) | $0.19 | $0.25 (+30 %) | $0.26 | $0.87 (×3.3) |
| Claude output tokens | 0.9 k | 2.0 k | 3.5 k | 14.5 k |
| Duration | 10 s | 42 s | 33 s | ~126 s |
| External calls (other subscription) | – | 1 Gemini (21 s) | – | 1 Gemini (65 s) |
| Planted bugs found | **4 / 4** | **4 / 4** | – | – |
| Hidden acceptance tests (11) | – | – | **11 / 11** | **11 / 11** |
| Extra edge cases handled (of 5 probed) | – | – | 1 / 5 | 5 / 5 |

Extra edge cases probed after the runs (not in the ticket): Unicode minus `−12,50 €` and accounting negative `(12.50)` must not become positive, `0.123` must not be silently rounded, a 30-digit number must raise `ValueError` (not `InvalidOperation`), `12,505 €` must not be silently rounded. Plain Claude turned both negatives into positive prices and rounded silently; devconclave rejected them – found by the independent Gemini review and fixed in one round with tests.

## What this means

- **devconclave does not save tokens compared to a single plain prompt.** It spends more: +30 % for a review, about 3× for a ticket. The savings in its design are relative to running a full multi-agent pipeline for every task, not relative to one prompt.
- **Review of obvious bugs:** no quality gain. Both found all four bugs. The extra value is that every finding was confirmed by a second, independent model ("both").
- **Implementation:** same result on the ticket's own criteria, but noticeably more robust code – the independent review caught two sign bugs and silent rounding that the plain run shipped. For code handling money, contracts or user data that is worth the extra cost; for small chores it is not.
- **Practical rule:** use plain prompts for small tasks (devconclave's triage does the same for `small` tickets), use `develop` for normal/large tickets where a wrong edge case is expensive, use `review` when you want a second opinion you can trust.

## Found while benchmarking

Claude Code blocks its Write tool inside `.git/`, so `develop` could not put `spec.md` into `.git/devconclave/` and fell back to its scratchpad. Fixed: the work folder is now `.devconclave/` in the project root, with its own `.gitignore`.
