#!/usr/bin/env python3
"""devconclave checks: run the project's tests and count fix rounds. No LLM.

Usage:
  checks.py tests [--root .] [--tail 60]   JSON {passed, returncode, output}; exit 0 pass, 1 fail, 5 config
  checks.py round <ticket> [--root .]      next fix round; exit 4 when max_rounds is used up
"""
from __future__ import annotations

import argparse
import json
import subprocess
import sys
from pathlib import Path

from providers import CONFIG_NAME, ConfigError, load_config, ticket_dir

TEST_TIMEOUT = 1800


def _positive(value: str) -> int:
    n = int(value)
    if n < 1:
        raise argparse.ArgumentTypeError("must be at least 1")
    return n


class ChecksError(Exception):
    pass


class RoundsExceeded(Exception):
    pass


def _config(root: Path):
    try:
        return load_config(Path(root) / CONFIG_NAME)
    except ConfigError as e:
        raise ChecksError(str(e)) from e


def run_tests(root: Path, tail: int = 60) -> dict:
    """Run the configured test command; return only the tail of the output to save tokens."""
    cfg = _config(root)
    if not cfg.tests:
        raise ChecksError(f"no `tests` command in {CONFIG_NAME}")
    try:
        # the command comes from the user's own config file, like a Makefile target
        proc = subprocess.run(cfg.tests, shell=True, cwd=root, capture_output=True, text=True,
                              errors="replace", timeout=TEST_TIMEOUT)
    except subprocess.TimeoutExpired:
        return {"passed": False, "returncode": None, "output": f"tests timed out after {TEST_TIMEOUT}s"}
    lines = (proc.stdout + proc.stderr).rstrip().splitlines()
    return {"passed": proc.returncode == 0, "returncode": proc.returncode, "output": "\n".join(lines[-tail:])}


def next_round(root: Path, ticket: str) -> int:
    cfg = _config(root)
    try:
        state = ticket_dir(root, ticket) / "rounds.json"
    except ConfigError as e:
        raise ChecksError(str(e)) from e
    try:
        used = int(json.loads(state.read_text(encoding="utf-8"))["rounds"]) if state.exists() else 0
    except (OSError, ValueError, KeyError, TypeError) as e:
        raise ChecksError(f"rounds file {state} is corrupt ({e}), check or delete it") from e
    if used >= cfg.max_rounds:
        raise RoundsExceeded(f"ticket {ticket}: {used}/{cfg.max_rounds} fix rounds used, hand over to the human")
    state.parent.mkdir(parents=True, exist_ok=True)
    state.write_text(json.dumps({"rounds": used + 1}), encoding="utf-8")
    return used + 1


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description="Run tests / count fix rounds (devconclave).")
    sub = ap.add_subparsers(dest="cmd", required=True)
    t = sub.add_parser("tests")
    t.add_argument("--root", type=Path, default=Path.cwd())
    t.add_argument("--tail", type=_positive, default=60)
    r = sub.add_parser("round")
    r.add_argument("ticket")
    r.add_argument("--root", type=Path, default=Path.cwd())
    a = ap.parse_args(argv)
    try:
        if a.cmd == "tests":
            res = run_tests(a.root, a.tail)
            print(json.dumps(res, ensure_ascii=False))
            return 0 if res["passed"] else 1
        print(json.dumps({"round": next_round(a.root, a.ticket)}))
        return 0
    except RoundsExceeded as e:
        print(str(e), file=sys.stderr)
        return 4
    except ChecksError as e:
        print(f"config error: {e}", file=sys.stderr)
        return 5


if __name__ == "__main__":
    sys.exit(main())
