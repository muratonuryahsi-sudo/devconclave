#!/usr/bin/env python3
"""Install devconclave for agents that read SKILL.md (Codex, Copilot, Cursor, VS Code, Antigravity …).

Claude Code users install the plugin instead:
  /plugin install devconclave --marketplace muratonuryahsi-sudo/devconclave

Usage:
  python3 install.py                      # core to ~/.devconclave, skills to every agent folder found
  python3 install.py --targets agents,copilot
  python3 install.py --dry-run
  python3 install.py --uninstall

Targets: agents (~/.agents/skills: Codex, Cursor, VS Code, Gemini-based agents), copilot (~/.copilot/skills),
gemini (~/.gemini/skills). "auto" = agents plus every other target whose folder already exists.
"""
from __future__ import annotations

import argparse
import re
import shutil
import sys
from pathlib import Path

SRC = Path(__file__).resolve().parent
CORE_ITEMS = ["scripts", "templates", "agents", "config.example.toml", "LICENSE", "README.md"]
TARGETS = {"agents": ".agents/skills", "copilot": ".copilot/skills", "gemini": ".gemini/skills"}
MARKER = ".devconclave-installed"
PREFIX = "devconclave-"


class InstallError(Exception):
    pass


def _targets(home: Path, spec: str) -> list[Path]:
    if spec == "auto":
        names = ["agents"] + [n for n in TARGETS if n != "agents" and (home / TARGETS[n]).parent.exists()]
    else:
        names = [n.strip() for n in spec.split(",") if n.strip()]
    unknown = [n for n in names if n not in TARGETS]
    if unknown:
        raise InstallError(f"unknown target(s): {', '.join(unknown)} (known: {', '.join(TARGETS)})")
    return [home / TARGETS[n] for n in names]


def _skill_text(text: str, name: str, core: Path) -> str:
    text = re.sub(r"(?m)^name:\s*\S+", f"name: {PREFIX}{name}", text, count=1)
    return text.replace("${CLAUDE_PLUGIN_ROOT}", str(core))


def install(home: Path, targets: str = "auto", dry_run: bool = False) -> None:
    home = Path(home)
    core = home / ".devconclave"
    skills = sorted(p for p in (SRC / "skills").iterdir() if (p / "SKILL.md").exists())
    plan = []
    for base in _targets(home, targets):
        for skill in skills:
            dest = base / f"{PREFIX}{skill.name}"
            if dest.exists() and not (dest / MARKER).exists():
                raise InstallError(f"{dest} exists and was not installed by devconclave – not touching it")
            plan.append((skill, dest))
    if core.exists() and not (core / MARKER).exists():
        raise InstallError(f"{core} exists and was not installed by devconclave – not touching it")

    print(f"core   → {core}")
    for skill, dest in plan:
        print(f"skill  → {dest}")
    if dry_run:
        print("(dry run, nothing changed)")
        return

    if core.exists():
        shutil.rmtree(core)
    core.mkdir(parents=True)
    for item in CORE_ITEMS:
        src = SRC / item
        if src.is_dir():
            shutil.copytree(src, core / item, ignore=shutil.ignore_patterns("__pycache__", "*.pyc"))
        elif src.exists():
            shutil.copy2(src, core / item)
    (core / MARKER).write_text("installed by devconclave install.py\n")

    for skill, dest in plan:
        if dest.exists():
            shutil.rmtree(dest)
        dest.mkdir(parents=True)
        text = (skill / "SKILL.md").read_text(encoding="utf-8")
        (dest / "SKILL.md").write_text(_skill_text(text, skill.name, core), encoding="utf-8")
        (dest / MARKER).write_text("installed by devconclave install.py\n")

    print("\nNext: copy the example config into your project and map the tiers to your models:")
    print(f"  cp {core}/config.example.toml <project>/.devconclave.toml")
    print("Then ask your agent to use devconclave-review, devconclave-develop or devconclave-sprint-plan.")
    if any(".copilot" in str(dest) for _, dest in plan):
        print("GitHub Copilot CLI: start it with  --add-dir ~/.devconclave  so it may run the scripts.")


def uninstall(home: Path) -> None:
    home = Path(home)
    removed = []
    for rel in TARGETS.values():
        base = home / rel
        for dest in base.glob(f"{PREFIX}*") if base.exists() else []:
            if (dest / MARKER).exists():
                shutil.rmtree(dest)
                removed.append(dest)
    core = home / ".devconclave"
    if (core / MARKER).exists():
        shutil.rmtree(core)
        removed.append(core)
    print("\n".join(f"removed {p}" for p in removed) or "nothing to remove")


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description="Install devconclave skills for SKILL.md-compatible agents.")
    ap.add_argument("--targets", default="auto", help="auto or comma list of: " + ", ".join(TARGETS))
    ap.add_argument("--home", type=Path, default=Path.home(), help=argparse.SUPPRESS)
    ap.add_argument("--dry-run", action="store_true")
    ap.add_argument("--uninstall", action="store_true")
    a = ap.parse_args(argv)
    try:
        if a.uninstall:
            uninstall(a.home)
        else:
            install(a.home, a.targets, a.dry_run)
    except InstallError as e:
        print(f"install error: {e}", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
