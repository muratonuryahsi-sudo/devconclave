#!/usr/bin/env python3
"""devconclave triage: how much process does a ticket need? Rules only, no LLM.

Usage: triage.py --ticket-file ticket.md [--points 3]
Prints JSON: size (small|normal|large), flags, has_acceptance_criteria, reasons, steps.
"""
from __future__ import annotations

import argparse
import json
import re
import sys
from pathlib import Path

FLAGS = {
    "migration": r"\bmigration|\bmigrat|alembic|schema.?(change|änderung)|datenbank-?schema|neue tabelle|"
                 r"new table|alter table",
    "security": r"upload|login|passw|\bo?auth(entic\w*|ori[sz]\w*|n)?\b|autori[sz]\w*|token|secret|geheim|permission|berechtigung|\brole\b|\brolle\b|"
                r"session|cookie|csrf|encrypt|verschlüssel|payment|\bllm\b|\bprompt",
    "new_interface": r"\bnew (rest |http )?(endpoint|route|api)|\bneue[nrs]? (rest-?)?(api|route|schnittstelle|"
                     r"endpunkt)|\bendpoint\b|\bapi-route|\bwebhook",
}
ACCEPTANCE = re.compile(
    r"acceptance criteria|akzeptanzkriterien|\bdone when\b|^\s*- \[ \]|"
    r"\bgiven\b.{0,300}\bwhen\b.{0,300}\bthen\b|\bgegeben\b.{0,300}\bwenn\b.{0,300}\bdann\b",
    re.I | re.S | re.M)
SIZES = ["small", "normal", "large"]
SHORT_WORDS = 40


def _bigger(a: str, b: str) -> str:
    return max(a, b, key=SIZES.index)


def triage(text: str, story_points: float | None = None) -> dict:
    reasons = []
    if story_points is not None:
        size = "small" if story_points <= 2 else "normal" if story_points <= 5 else "large"
        reasons.append(f"{story_points:g} story points → {size}")
    else:
        words = len(text.split())
        size = "small" if words < SHORT_WORDS else "normal"
        reasons.append(f"no story points, {words} words → {size}")
    flags = [name for name, rx in FLAGS.items() if re.search(rx, text, re.I)]
    for flag in flags:
        new = "large" if flag in ("security", "migration") else "normal"
        if SIZES.index(new) > SIZES.index(size):
            reasons.append(f"{flag} → at least {new}")
        size = _bigger(size, new)
    has_ac = bool(ACCEPTANCE.search(text))
    if size == "small":
        steps = ["code", "tests", "commit"]
    else:
        steps = ([] if has_ac else ["spec"]) + (["architecture"] if size == "large" else [])
        steps += ["approve", "tests_first", "code", "tests", "review", "pr"]
    if size != "small" and not has_ac:
        reasons.append("no acceptance criteria → write a short spec first")
    return {"size": size, "story_points": story_points, "flags": flags, "has_acceptance_criteria": has_ac,
            "reasons": reasons, "steps": steps}


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description="Decide how much process a ticket needs (devconclave).")
    ap.add_argument("--ticket-file", type=Path, required=True)
    ap.add_argument("--points", type=float, help="story points from the ticket, if any")
    a = ap.parse_args(argv)
    try:
        text = a.ticket_file.read_text(encoding="utf-8")
    except OSError as e:
        print(f"cannot read ticket file: {e}", file=sys.stderr)
        return 1
    print(json.dumps(triage(text, a.points), ensure_ascii=False))
    return 0


if __name__ == "__main__":
    sys.exit(main())
