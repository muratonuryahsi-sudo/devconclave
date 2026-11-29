#!/usr/bin/env python3
"""devconclave context collector.

Gathers everything a reviewer needs into a small bundle, without any LLM:
diff (lockfiles removed), PR/branch title and description, linked GitHub issues,
CI status. Skills hand the bundle to providers.py.

Usage:
  context.py review [--pr 12] [--base main] [--root .] [--ignore 'dist/**' ...]

Prints a JSON summary with the bundle path. Exit 1 on errors.
"""
from __future__ import annotations

import argparse
import fnmatch
import json
import re
import subprocess
import sys
from pathlib import Path

from providers import work_dir

LOCKFILES = ["package-lock.json", "yarn.lock", "pnpm-lock.yaml", "bun.lock", "bun.lockb", "uv.lock",
             "poetry.lock", "Pipfile.lock", "Cargo.lock", "go.sum", "composer.lock", "Gemfile.lock"]
JIRA_KEY = re.compile(r"\b[A-Z][A-Z0-9]+-\d+\b")
GITHUB_REF = re.compile(r"(?<![\w/])#\d+\b")
MAX_ISSUES = 3


class ContextError(Exception):
    pass


def _default_runner(cmd, **kwargs):
    return subprocess.run(cmd, **kwargs)


def _run(runner, cmd, root, check=True) -> str:
    try:
        proc = runner(cmd, cwd=root, capture_output=True, text=True, timeout=120)
    except (OSError, subprocess.TimeoutExpired) as e:
        raise ContextError(f"{' '.join(cmd[:3])} failed: {e}") from e
    if check and proc.returncode != 0:
        raise ContextError(f"{' '.join(cmd[:3])} failed: {(proc.stderr or '').strip()[:300]}")
    return proc.stdout or ""


# ---------- pure helpers ----------

def ticket_keys(text: str) -> list[str]:
    found = JIRA_KEY.findall(text) + GITHUB_REF.findall(text)
    return list(dict.fromkeys(found))  # unique, keep order


def _unquote(path: str) -> str:
    """Undo git's path quoting: "b/\\303\\244.py" -> b/ä.py"""
    if len(path) >= 2 and path[0] == path[-1] == '"':
        raw = path[1:-1].encode("latin-1", "backslashreplace").decode("unicode_escape")
        return raw.encode("latin-1").decode("utf-8", "replace")
    return path


def _section_name(part: str) -> str:
    lines = part.splitlines()
    for prefix, side in (("+++ ", "b/"), ("--- ", "a/")):
        for line in lines[1:8]:
            if line.startswith(prefix) and line[4:] != "/dev/null":
                name = _unquote(line[4:])
                return name[2:] if name.startswith(side) else name
    header = lines[0][len("diff --git "):]
    m = re.fullmatch(r'"?a/(.+?)"? "?b/\1"?', header)  # binary/mode-only change: same path twice
    return _unquote(f'"{m.group(1)}"') if m and "\\" in m.group(1) else (m.group(1) if m else header)


def _sections(diff: str) -> list[tuple[str, str]]:
    """Split a diff into (path, text) per file. Never drops a section."""
    out = []
    for part in re.split(r"(?m)^(?=diff --git )", diff):
        if part.startswith("diff --git "):
            out.append((_section_name(part), part))
    return out


def changed_files(diff: str) -> list[str]:
    return [name for name, _ in _sections(diff)]


def filter_diff(diff: str, extra_ignore: list[str] | None = None) -> tuple[str, list[str]]:
    patterns = LOCKFILES + list(extra_ignore or [])
    kept, dropped = [], []
    for name, part in _sections(diff):
        base = name.rsplit("/", 1)[-1]
        if any(fnmatch.fnmatchcase(name, p) or fnmatch.fnmatchcase(base, p) for p in patterns):
            dropped.append(name)
        else:
            kept.append(part)
    return "".join(kept), dropped


# ---------- gathering ----------

def _issues(keys: list[str], root: Path, runner) -> dict:
    issues = {}
    for key in [k for k in keys if k.startswith("#")][:MAX_ISSUES]:
        try:
            raw = _run(runner, ["gh", "issue", "view", key[1:], "--json", "title,body"], root)
            issues[key] = json.loads(raw)
        except (ContextError, ValueError):
            continue  # a PR number or no access: not fatal
    return issues


def gather(root: Path, *, pr: str | None = None, base: str = "main", ignore: list[str] | None = None,
           runner=None) -> dict:
    runner = runner or _default_runner
    if pr:
        try:
            info = json.loads(_run(runner, ["gh", "pr", "view", pr, "--json",
                                            "title,body,url,headRefName,baseRefName"], root))
        except ValueError as e:
            raise ContextError(f"unexpected answer from gh pr view: {e}") from e
        diff = _run(runner, ["gh", "pr", "diff", pr], root)
        ci = _run(runner, ["gh", "pr", "checks", pr], root, check=False).strip() or "no checks reported"
        title, body, url = info.get("title", ""), info.get("body") or "", info.get("url", "")
        ref_text = " ".join([title, body, info.get("headRefName", "")])
    else:
        branch = _run(runner, ["git", "rev-parse", "--abbrev-ref", "HEAD"], root).strip()
        diff = _run(runner, ["git", "diff", f"{base}...HEAD"], root)
        log = _run(runner, ["git", "log", f"{base}..HEAD", "--format=%s"], root)
        title, body, url, ci = branch, "Commits:\n" + log, "", "not checked (local branch)"
        ref_text = " ".join([branch, log])
    keys = ticket_keys(ref_text)
    filtered, dropped = filter_diff(diff, ignore)
    return {"title": title, "body": body, "url": url, "tickets": keys, "issues": _issues(keys, root, runner),
            "ci": ci, "diff": filtered, "files": changed_files(filtered), "dropped": dropped}


def write_bundle(target: Path, data: dict) -> Path:
    target.mkdir(parents=True, exist_ok=True)
    lines = [f"# {data['title']}", ""]
    if data.get("url"):
        lines += [f"URL: {data['url']}", ""]
    lines += ["## Description", data.get("body") or "(none)", "",
              "## Linked tickets", ", ".join(data.get("tickets") or []) or "(none found)", ""]
    for key, issue in (data.get("issues") or {}).items():
        lines += [f"### {key}: {issue.get('title', '')}", issue.get("body") or "", ""]
    lines += ["## CI", data.get("ci") or "(unknown)", "",
              "## Changed files", *[f"- {f}" for f in data.get("files") or []], ""]
    if data.get("dropped"):
        lines += ["## Not included (lockfiles/ignored)", *[f"- {f}" for f in data["dropped"]], ""]
    (target / "meta.md").write_text("\n".join(lines), encoding="utf-8")
    (target / "diff.patch").write_text(data.get("diff", ""), encoding="utf-8")
    return target


# ---------- command line ----------

def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description="Collect review context (devconclave).")
    ap.add_argument("mode", choices=["review"])
    ap.add_argument("--pr", help="pull request number or URL (default: current branch vs --base)")
    ap.add_argument("--base", default="main")
    ap.add_argument("--root", type=Path, default=Path.cwd())
    ap.add_argument("--ignore", action="append", default=[], help="extra glob to leave out of the diff")
    a = ap.parse_args(argv)
    try:
        data = gather(a.root, pr=a.pr, base=a.base, ignore=a.ignore, runner=_default_runner)
    except ContextError as e:
        print(f"context error: {e}", file=sys.stderr)
        return 1
    ident = a.pr.rstrip("/").rsplit("/", 1)[-1] if a.pr else data["title"]
    safe = re.sub(r"[^A-Za-z0-9_.-]", "_", ident).strip(".") or "current"
    out = write_bundle(work_dir(a.root) / f"review-{safe}", data)
    print(json.dumps({"bundle": str(out), "title": data["title"], "tickets": data["tickets"],
                      "ci": data["ci"].splitlines()[0] if data["ci"] else "", "files": data["files"],
                      "dropped": data["dropped"], "diff_bytes": len(data["diff"].encode("utf-8"))},
                     ensure_ascii=False))
    return 0


if __name__ == "__main__":
    sys.exit(main())
