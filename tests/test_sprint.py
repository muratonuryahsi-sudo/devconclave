import json
import subprocess
from datetime import date

import pytest

import providers as p
import sprint as s


# ---------- velocity ----------

BACKLOG = {"items": [
    {"key": "A-1", "points": 3, "status": "done", "sprint": "S1"},
    {"key": "A-2", "points": 5, "status": "done", "sprint": "S1"},
    {"key": "A-3", "points": 8, "status": "done", "sprint": "S2"},
    {"key": "A-4", "points": 2, "status": "done", "sprint": "S3"},
    {"key": "A-5", "points": 3, "status": "done", "sprint": "S3"},
    {"key": "A-6", "points": 5, "status": "open", "sprint": "S3"},
    {"key": "A-7", "points": None, "status": "done", "sprint": "S3"},
]}


def test_velocity_is_average_of_last_sprints():
    v = s.velocity(BACKLOG["items"])
    assert v["per_sprint"] == {"S1": 8, "S2": 8, "S3": 5}
    assert v["velocity"] == pytest.approx(7.0)


def test_velocity_uses_last_n():
    assert s.velocity(BACKLOG["items"], last=1)["velocity"] == 5


def test_velocity_without_history():
    assert s.velocity([])["velocity"] is None


# ---------- poker ----------

def test_poker_consensus_and_discussion():
    est = [
        {"model": "a", "estimates": {"T-1": 3, "T-2": 2, "T-3": 8}},
        {"model": "b", "estimates": {"T-1": 5, "T-2": 8, "T-3": 13}},
        {"model": "c", "estimates": {"T-1": 3, "T-2": 3, "T-3": 8}},
    ]
    r = s.poker(est)
    assert r["T-1"]["consensus"] and r["T-1"]["value"] == 3
    assert not r["T-2"]["consensus"] and r["T-2"]["value"] is None
    assert r["T-3"]["consensus"] and r["T-3"]["value"] == 8 and r["T-3"]["split_hint"]


def test_poker_snaps_to_fibonacci_and_ignores_missing():
    r = s.poker([{"model": "a", "estimates": {"T-1": 4}}, {"model": "b", "estimates": {}}])
    assert r["T-1"]["values"] == {"a": 5}


def test_poker_rejects_garbage():
    r = s.poker([{"model": "a", "estimates": {"T-1": "viel"}}, {"model": "b", "estimates": {"T-1": 2}}])
    assert r["T-1"]["values"] == {"b": 2}


def test_parse_estimates_from_model_text():
    text = 'Here you go:\n```json\n{"T-1": 3, "T-2": 5}\n```\nthanks'
    assert s.parse_estimates(text) == {"T-1": 3, "T-2": 5}
    with pytest.raises(s.SprintError):
        s.parse_estimates("no json here")


# ---------- plan: capacity and deadlines ----------

def _draft(**over):
    d = {
        "sprint": {"name": "S4", "start": "2026-11-30", "end": "2026-12-11"},  # Mon .. Fri, 10 workdays
        "team": [{"name": "Ana", "hours": 15}, {"name": "Ben", "hours": 15}],
        "stories": [
            {"key": "N-1", "title": "API", "points": 3, "assignee": "Ana"},
            {"key": "N-2", "title": "UI", "points": 2, "assignee": "Ana", "depends_on": ["N-1"]},
            {"key": "N-3", "title": "Docs from partner", "points": 1, "assignee": "Ben", "external": True},
        ],
    }
    d.update(over)
    return d


def test_workdays_skip_weekends():
    days = s.workdays(date(2026, 11, 30), date(2026, 12, 11))
    assert len(days) == 10 and all(d.weekday() < 5 for d in days)


def test_plan_capacity_ok():
    r = s.plan(_draft(), velocity=8)
    assert r["total_points"] == 6 and r["capacity_ok"]


def test_plan_over_capacity_warns():
    r = s.plan(_draft(), velocity=4)
    assert not r["capacity_ok"] and r["over_by"] == 2
    assert any("capacity" in w for w in r["warnings"])


def test_due_dates_respect_dependencies_and_buffer():
    r = s.plan(_draft(), velocity=8)
    due = {k: date.fromisoformat(v) for k, v in r["due"].items()}
    assert due["N-2"] > due["N-1"]
    assert due["N-2"] <= date(2026, 12, 10)  # never on the last day
    assert all(d.weekday() < 5 for d in due.values())


def test_external_items_get_early_deadline():
    r = s.plan(_draft(), velocity=8)
    assert date.fromisoformat(r["due"]["N-3"]) <= date(2026, 12, 4)  # first half


def test_deadlines_are_spread_not_all_at_end():
    stories = [{"key": f"K-{i}", "title": "x", "points": 1, "assignee": "Ana"} for i in range(4)]
    r = s.plan(_draft(stories=stories), velocity=8)
    assert len(set(r["due"].values())) > 1


def test_absent_days_are_not_workdays_for_that_person():
    team = [{"name": "Ana", "hours": 15, "absent": ["2026-11-30", "2026-12-01", "2026-12-02"]}]
    stories = [{"key": "N-1", "title": "x", "points": 1, "assignee": "Ana"}]
    r = s.plan(_draft(team=team, stories=stories), velocity=8)
    assert date.fromisoformat(r["due"]["N-1"]) >= date(2026, 12, 3)


def test_unknown_dependency_and_cycle_are_reported():
    stories = [
        {"key": "A", "title": "a", "points": 1, "assignee": "Ana", "depends_on": ["B"]},
        {"key": "B", "title": "b", "points": 1, "assignee": "Ana", "depends_on": ["A"]},
        {"key": "C", "title": "c", "points": 1, "assignee": "Ana", "depends_on": ["ZZZ"]},
    ]
    r = s.plan(_draft(stories=stories), velocity=8)
    text = " ".join(r["warnings"])
    assert "cycle" in text and "ZZZ" in text


def test_unassigned_and_unestimated_are_warned():
    stories = [{"key": "A", "title": "a", "points": None, "assignee": None}]
    r = s.plan(_draft(stories=stories), velocity=8)
    text = " ".join(r["warnings"])
    assert "no points" in text and "no assignee" in text


def test_plan_without_velocity_skips_capacity():
    r = s.plan(_draft(), velocity=None)
    assert r["capacity_ok"] is None
    assert any("velocity" in w for w in r["warnings"])


def test_invalid_sprint_dates():
    with pytest.raises(s.SprintError):
        s.plan(_draft(sprint={"name": "x", "start": "2026-12-11", "end": "2026-11-30"}), velocity=8)


# ---------- CLI ----------

def test_cli_plan(tmp_path, capsys):
    (tmp_path / "draft.json").write_text(json.dumps(_draft()))
    (tmp_path / "backlog.json").write_text(json.dumps(BACKLOG))
    assert s.main(["plan", str(tmp_path / "draft.json"), "--backlog", str(tmp_path / "backlog.json")]) == 0
    out = json.loads(capsys.readouterr().out)
    assert out["velocity"] == pytest.approx(7.0) and "N-1" in out["due"]


def test_cli_poker(tmp_path, capsys):
    a = tmp_path / "a.json"
    a.write_text(json.dumps({"model": "a", "estimates": {"T-1": 3}}))
    b = tmp_path / "b.txt"
    b.write_text('```json\n{"T-1": 5}\n```')
    assert s.main(["poker", str(a), str(b)]) == 0
    out = json.loads(capsys.readouterr().out)
    assert out["T-1"]["consensus"]


# ---------- providers --target ----------

def test_providers_single_target(tmp_path, monkeypatch, capsys):
    monkeypatch.setattr(p.shutil, "which", lambda name: f"/usr/local/bin/{name}")
    (tmp_path / ".devconclave.toml").write_text('[tiers]\nindependent = ["gemini:g1", "copilot:auto"]\n')
    task = tmp_path / "t.md"
    task.write_text("estimate")
    calls = []

    def run(cmd, **kw):
        calls.append(cmd)
        return subprocess.CompletedProcess(cmd, 0, "ok", "")

    monkeypatch.setattr(p, "_default_runner", run)
    assert p.main(["--target", "copilot:auto", "--task", str(task), "--root", str(tmp_path), "--json"]) == 0
    assert calls[0][0].endswith("copilot")
    assert json.loads(capsys.readouterr().out)["provider"] == "copilot"


def test_providers_needs_tier_or_target(tmp_path):
    task = tmp_path / "t.md"
    task.write_text("x")
    with pytest.raises(SystemExit):
        p.main(["--task", str(task), "--root", str(tmp_path)])


def test_providers_list_targets(tmp_path, capsys):
    (tmp_path / ".devconclave.toml").write_text(
        '[tiers]\ncheap = ["claude:haiku", "gemini:g1"]\nindependent = ["gemini:g1", "copilot:auto"]\n')
    assert p.main(["--list", "cheap,independent", "--root", str(tmp_path)]) == 0
    assert capsys.readouterr().out.split() == ["claude:haiku", "gemini:g1", "copilot:auto"]


def test_overload_warning_names_the_person():
    stories = [{"key": "N-1", "title": "x", "points": 8, "assignee": "Ana"}]
    r = s.plan(_draft(stories=stories), velocity=8)
    w = " ".join(r["warnings"])
    assert "Ana" in w and "share" in w


# ---------- review findings ----------

def test_full_share_fits_without_warning():
    stories = [{"key": f"K-{i}", "title": "x", "points": 1, "assignee": "Ana"} for i in range(4)]  # share 4
    r = s.plan(_draft(stories=stories), velocity=8)
    assert r["warnings"] == []
    assert max(r["due"].values()) == "2026-12-10"


def test_capacity_ok_plan_has_no_warnings():
    stories = [{"key": "N-1", "title": "API", "points": 2, "assignee": "Ana"},
               {"key": "N-2", "title": "UI", "points": 2, "assignee": "Ana", "depends_on": ["N-1"]},
               {"key": "N-3", "title": "Docs", "points": 1, "assignee": "Ben", "external": True}]
    assert s.plan(_draft(stories=stories), velocity=8)["warnings"] == []


def test_capping_never_breaks_dependencies():
    stories = [{"key": "N-1", "title": "a", "points": 8, "assignee": "Ana"},
               {"key": "N-2", "title": "b", "points": 1, "assignee": "Ben", "depends_on": ["N-1"], "external": True}]
    r = s.plan(_draft(stories=stories), velocity=8)
    assert r["due"]["N-2"] > r["due"]["N-1"]
    assert any("N-2" in w and "N-1" in w for w in r["warnings"])


def test_dependency_shift_skips_absent_days():
    team = [{"name": "Ana", "hours": 15, "absent": ["2026-12-03"]}, {"name": "Ben", "hours": 15}]
    stories = [{"key": "N-1", "title": "a", "points": 1, "assignee": "Ben"},
               {"key": "N-2", "title": "b", "points": 1, "assignee": "Ana", "depends_on": ["N-1"]}]
    r = s.plan(_draft(team=team, stories=stories), velocity=8)
    assert r["due"]["N-1"] == "2026-12-02"
    assert r["due"]["N-2"] != "2026-12-03"


def test_fully_absent_person_is_warned():
    team = [{"name": "Ana", "hours": 15, "absent": [f"2026-12-{d:02d}" for d in range(1, 12)] + ["2026-11-30"]}]
    stories = [{"key": "N-1", "title": "a", "points": 1, "assignee": "Ana"}]
    assert any("absent" in w for w in s.plan(_draft(team=team, stories=stories), velocity=8)["warnings"])


def test_zero_points_counts_as_missing():
    stories = [{"key": "N-1", "title": "a", "points": 0, "assignee": "Ana"}]
    r = s.plan(_draft(stories=stories), velocity=8)
    assert any("no points" in w for w in r["warnings"])


def test_parse_nested_and_noisy_json():
    assert s.parse_estimates('```json\n{"estimates": {"T-1": 3}}\n```') == {"T-1": 3}
    assert s.parse_estimates('{"T-1": 3} {Notiz}') == {"T-1": 3}
    assert s.parse_estimates('Note {draft} then {"T-2": 5}') == {"T-2": 5}


def test_velocity_last_must_be_positive():
    with pytest.raises(s.SprintError):
        s.velocity(BACKLOG["items"], last=0)
