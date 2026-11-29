#!/usr/bin/env python3
"""devconclave sprint maths – everything in sprint planning that needs no LLM.

Usage:
  sprint.py velocity --backlog backlog.json [--last 3]
  sprint.py poker <estimates> [<estimates> ...]     files: {"model", "estimates"} JSON, providers.py --json
                                                    output, or raw model text containing a JSON object
  sprint.py plan draft.json [--backlog backlog.json | --velocity 8]

backlog.json: {"items": [{"key", "points", "status": "done|open", "sprint"}]}  (sprints in chronological order)
draft.json:   {"sprint": {"name", "start", "end"}, "team": [{"name", "hours", "absent": [dates]}],
               "stories": [{"key", "title", "points", "assignee", "depends_on": [keys], "external": bool}]}
"""
from __future__ import annotations

import argparse
import json
import math
import re
import sys
from datetime import date, timedelta
from pathlib import Path

FIB = [1, 2, 3, 5, 8, 13, 21, 40]
SPLIT_FROM = 8


class SprintError(Exception):
    pass


# ---------- velocity ----------

def velocity(items: list[dict], last: int = 3) -> dict:
    if last < 1:
        raise SprintError("--last must be at least 1")
    per_sprint: dict[str, float] = {}
    for it in items:
        if it.get("sprint") is None:
            continue
        per_sprint.setdefault(it["sprint"], 0)
        if it.get("status") == "done" and isinstance(it.get("points"), (int, float)):
            per_sprint[it["sprint"]] += it["points"]
    done = {k: v for k, v in per_sprint.items() if v > 0}
    recent = list(done.values())[-last:]
    return {"per_sprint": done, "velocity": sum(recent) / len(recent) if recent else None,
            "sprints_used": list(done)[-last:]}


# ---------- poker ----------

def _snap(value) -> int | None:
    if isinstance(value, bool) or not isinstance(value, (int, float)) or value <= 0:
        return None
    return min(FIB, key=lambda f: (abs(f - value), -f))  # tie → higher card


def parse_estimates(text: str) -> dict:
    """First JSON object in a model answer → {key: number}. Tolerates fences, nesting and noise."""
    decoder = json.JSONDecoder()
    for i, ch in enumerate(text):
        if ch != "{":
            continue
        try:
            data, _ = decoder.raw_decode(text, i)
        except ValueError:
            continue
        if isinstance(data, dict) and isinstance(data.get("estimates"), dict):
            data = data["estimates"]
        if isinstance(data, dict) and data:
            return data
    raise SprintError("no JSON object with estimates found in the answer")


def poker(estimates: list[dict]) -> dict:
    keys = list(dict.fromkeys(k for e in estimates for k in (e.get("estimates") or {})))
    result = {}
    for key in keys:
        values = {}
        for e in estimates:
            card = _snap((e.get("estimates") or {}).get(key))
            if card is not None:
                values[e.get("model", "?")] = card
        idx = sorted(FIB.index(v) for v in values.values())
        consensus = bool(idx) and idx[-1] - idx[0] <= 1
        value = FIB[math.ceil((idx[(len(idx) - 1) // 2] + idx[len(idx) // 2]) / 2)] if consensus else None
        result[key] = {"values": values, "consensus": consensus, "value": value,
                       "split_hint": bool(value and value >= SPLIT_FROM)}
    return result


# ---------- plan ----------

def workdays(start: date, end: date, absent: set[date] | None = None) -> list[date]:
    days, d = [], start
    while d <= end:
        if d.weekday() < 5 and d not in (absent or set()):
            days.append(d)
        d += timedelta(days=1)
    return days


def _order(stories: list[dict], warnings: list[str]) -> list[dict]:
    keys = {st["key"] for st in stories}
    deps = {}
    for st in stories:
        known = []
        for dep in st.get("depends_on") or []:
            if dep in keys:
                known.append(dep)
            else:
                warnings.append(f"{st['key']}: unknown dependency {dep} (outside this sprint?)")
        deps[st["key"]] = known
    ordered, placed = [], set()
    while len(ordered) < len(stories):
        ready = [st for st in stories if st["key"] not in placed and all(d in placed for d in deps[st["key"]])]
        if not ready:
            rest = [st["key"] for st in stories if st["key"] not in placed]
            warnings.append(f"dependency cycle between {', '.join(rest)}")
            ready = [st for st in stories if st["key"] not in placed]
        for st in ready:
            ordered.append(st)
            placed.add(st["key"])
    return ordered


def plan(draft: dict, velocity: float | None) -> dict:
    try:
        sp = draft["sprint"]
        start, end = date.fromisoformat(sp["start"]), date.fromisoformat(sp["end"])
    except (KeyError, ValueError, TypeError) as e:
        raise SprintError(f"sprint needs start and end dates (YYYY-MM-DD): {e}") from e
    days = workdays(start, end)
    if end < start or len(days) < 2:
        raise SprintError("sprint must span at least two workdays and end after it starts")
    stories, team = draft.get("stories") or [], draft.get("team") or []
    warnings: list[str] = []

    points = {}
    for st in stories:
        pts = st.get("points")
        if not isinstance(pts, (int, float)) or isinstance(pts, bool) or pts <= 0:
            warnings.append(f"{st['key']}: no points – estimate it first (counted as 1)")
            pts = 1
        points[st["key"]] = pts
    total = sum(points.values())

    if velocity is None:
        capacity_ok, over_by = None, None
        warnings.append("no velocity (no finished sprints): capacity not checked, deadlines assume the plan fits")
        rate_total = total
    else:
        capacity_ok, over_by = total <= velocity, max(0, total - velocity)
        if not capacity_ok:
            warnings.append(f"over capacity: {total:g} points planned, velocity {velocity:g} → drop or split "
                            f"{over_by:g} points")
        rate_total = velocity

    hours = {m["name"]: float(m.get("hours") or 0) for m in team}
    total_hours = sum(hours.values()) or 1
    personal = {m["name"]: workdays(start, end, {date.fromisoformat(a) for a in m.get("absent") or []})
                for m in team}
    last_ok = days[-2]                          # never plan for the last day
    external_cap = days[max(0, len(days) // 2 - 1)]  # outside deliveries: first half, buffer for delays

    due, used, warned_absent = {}, {}, set()
    for st in _order(stories, warnings):
        key, who = st["key"], st.get("assignee")
        if not who:
            warnings.append(f"{key}: no assignee")
        elif who not in hours:
            warnings.append(f"{key}: assignee {who} is not in the team list")
        my_days = personal.get(who)
        if who in personal and not my_days and who not in warned_absent:
            warnings.append(f"{who} is absent the whole sprint – reassign their stories")
            warned_absent.add(who)
        my_days = my_days or days
        plan_days = [d for d in my_days if d <= last_ok] or my_days  # 100 % of a share ends on last_ok
        share = rate_total * (hours[who] / total_hours) if who in hours else rate_total
        per_day = max(share, 0.001) / len(plan_days)
        used[who] = used.get(who, 0) + points[key]
        idx = max(0, math.ceil(round(used[who] / per_day, 6)) - 1)
        target = plan_days[idx] if idx < len(plan_days) else days[-1]
        deps = [d for d in st.get("depends_on") or [] if d in due]
        earliest = max([due[d] + timedelta(days=1) for d in deps], default=start)
        if target < earliest:
            target = next((d for d in my_days if d >= earliest), earliest)
            while target.weekday() >= 5:
                target += timedelta(days=1)
        cap = external_cap if st.get("external") else last_ok
        if target > cap:
            if earliest > cap:
                warnings.append(f"{key}: depends on {', '.join(deps)} – cannot be done by {cap.isoformat()}, "
                                f"earliest {min(target, days[-1]).isoformat()}; reorder or move to the next sprint")
                target = min(target, days[-1])
            else:
                if st.get("external"):
                    reason = "outside delivery, keep a buffer"
                elif who in hours:
                    reason = (f"{who} has {used[who]:g} points up to here, share of the velocity is {share:.1f} – "
                              f"move or split work")
                else:
                    reason = "too much for one sprint"
                warnings.append(f"{key}: due {target.isoformat()} is after {cap.isoformat()} ({reason})")
                target = cap
        due[key] = target
    return {"total_points": total, "velocity": velocity, "capacity_ok": capacity_ok, "over_by": over_by,
            "due": {k: v.isoformat() for k, v in due.items()}, "warnings": warnings}


# ---------- command line ----------

def _load(path: Path):
    try:
        return json.loads(Path(path).read_text(encoding="utf-8"))
    except (OSError, ValueError) as e:
        raise SprintError(f"cannot read {path}: {e}") from e


def _estimate_file(path: Path) -> dict:
    text = Path(path).read_text(encoding="utf-8")
    try:
        data = json.loads(text)
    except ValueError:
        return {"model": Path(path).stem, "estimates": parse_estimates(text)}
    if isinstance(data, dict) and "estimates" in data:
        return {"model": data.get("model", Path(path).stem), "estimates": data["estimates"]}
    if isinstance(data, dict) and "text" in data:  # providers.py --json output
        return {"model": f"{data.get('provider')}:{data.get('model')}", "estimates": parse_estimates(data["text"])}
    return {"model": Path(path).stem, "estimates": data if isinstance(data, dict) else {}}


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description="Sprint maths for devconclave (no LLM).")
    sub = ap.add_subparsers(dest="cmd", required=True)
    v = sub.add_parser("velocity")
    v.add_argument("--backlog", type=Path, required=True)
    v.add_argument("--last", type=int, default=3)
    pk = sub.add_parser("poker")
    pk.add_argument("files", nargs="+", type=Path)
    pl = sub.add_parser("plan")
    pl.add_argument("draft", type=Path)
    pl.add_argument("--backlog", type=Path)
    pl.add_argument("--velocity", type=float)
    a = ap.parse_args(argv)
    try:
        if a.cmd == "velocity":
            out = velocity(_load(a.backlog).get("items") or [], a.last)
        elif a.cmd == "poker":
            out = poker([_estimate_file(f) for f in a.files])
        else:
            vel = a.velocity
            if vel is None and a.backlog:
                vel = velocity(_load(a.backlog).get("items") or [])["velocity"]
            out = plan(_load(a.draft), vel)
    except (SprintError, OSError) as e:
        print(f"sprint error: {e}", file=sys.stderr)
        return 1
    print(json.dumps(out, ensure_ascii=False, indent=1))
    return 0


if __name__ == "__main__":
    sys.exit(main())
