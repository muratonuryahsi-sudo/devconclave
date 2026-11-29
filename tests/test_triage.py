import json
import subprocess
import sys

import pytest

import triage as t
import checks as k


# ---------- triage ----------

def test_story_points_decide_size():
    assert t.triage("Fix typo in footer", story_points=1)["size"] == "small"
    assert t.triage("Add export button", story_points=5)["size"] == "normal"
    assert t.triage("Rework the import", story_points=8)["size"] == "large"


@pytest.mark.parametrize("text,flag", [
    ("Add alembic migration for offers table", "migration"),
    ("Neue Datenbank-Migration für Angebote", "migration"),
    ("Users can upload PDF files", "security"),
    ("Login mit Passwort ermöglichen", "security"),
    ("Prompt for the LLM gets user input", "security"),
    ("New REST endpoint GET /offers", "new_interface"),
    ("Neue API-Route für den Export", "new_interface"),
])
def test_risk_flags(text, flag):
    assert flag in t.triage(text)["flags"]


def test_security_or_migration_makes_it_large_even_with_few_points():
    r = t.triage("Upload: limit file size to 10 MB", story_points=2)
    assert r["size"] == "large"
    assert any("security" in reason for reason in r["reasons"])


def test_new_interface_is_at_least_normal():
    assert t.triage("New endpoint for health check", story_points=1)["size"] == "normal"


def test_without_points_short_plain_text_is_small():
    assert t.triage("Fix typo in README heading")["size"] == "small"


def test_without_points_long_text_is_normal():
    text = " ".join(["The overview page should also show the supplier name and sort by date."] * 6)
    assert t.triage(text)["size"] == "normal"


@pytest.mark.parametrize("text", [
    "Acceptance criteria:\n- GIVEN a user WHEN x THEN y",
    "Akzeptanzkriterien\n- Gegeben ... Wenn ... Dann ...",
    "Done when:\n- [ ] export works\n- [ ] test added",
])
def test_detects_acceptance_criteria(text):
    assert t.triage(text)["has_acceptance_criteria"]


def test_missing_acceptance_criteria_needs_spec():
    r = t.triage("Make the export better", story_points=3)
    assert not r["has_acceptance_criteria"]
    assert r["steps"][0] == "spec"


def test_steps_per_size():
    assert t.triage("Fix typo", story_points=1)["steps"] == ["code", "tests", "commit"]
    normal = t.triage("Acceptance criteria:\n- GIVEN x WHEN y THEN z", story_points=3)["steps"]
    assert normal == ["approve", "tests_first", "code", "tests", "review", "pr"]
    large = t.triage("New endpoint /x", story_points=8)["steps"]
    assert large[:3] == ["spec", "architecture", "approve"]


def test_triage_cli(tmp_path, capsys):
    f = tmp_path / "ticket.md"
    f.write_text("Fix typo in README", encoding="utf-8")
    assert t.main(["--ticket-file", str(f), "--points", "1"]) == 0
    assert json.loads(capsys.readouterr().out)["size"] == "small"


# ---------- checks: tests and rounds ----------

def _config(tmp_path, tests_cmd, max_rounds=3):
    (tmp_path / ".devconclave.toml").write_text(
        f'tests = {json.dumps(tests_cmd)}\n[tiers]\nstrong = ["claude:opus"]\n[budget]\nmax_rounds = {max_rounds}\n',
        encoding="utf-8")


def test_run_tests_pass(tmp_path):
    _config(tmp_path, f"{sys.executable} -c \"print('3 passed')\"")
    r = k.run_tests(tmp_path)
    assert r["passed"] and "3 passed" in r["output"]


def test_run_tests_fail_keeps_only_tail(tmp_path):
    _config(tmp_path, f"{sys.executable} -c \"import sys; print('x\\n' * 500 + 'FAILED test_a'); sys.exit(1)\"")
    r = k.run_tests(tmp_path, tail=20)
    assert not r["passed"]
    assert "FAILED test_a" in r["output"]
    assert len(r["output"].splitlines()) <= 21


def test_run_tests_without_command(tmp_path):
    (tmp_path / ".devconclave.toml").write_text('[tiers]\nstrong = ["claude:opus"]\n', encoding="utf-8")
    with pytest.raises(k.ChecksError):
        k.run_tests(tmp_path)


def test_rounds_limit(tmp_path):
    _config(tmp_path, "true", max_rounds=2)
    assert k.next_round(tmp_path, "T-1") == 1
    assert k.next_round(tmp_path, "T-1") == 2
    with pytest.raises(k.RoundsExceeded):
        k.next_round(tmp_path, "T-1")
    assert k.next_round(tmp_path, "T-2") == 1


def test_checks_cli_exit_codes(tmp_path, capsys):
    _config(tmp_path, f"{sys.executable} -c \"import sys; sys.exit(1)\"", max_rounds=1)
    assert k.main(["tests", "--root", str(tmp_path)]) == 1
    assert k.main(["round", "T-9", "--root", str(tmp_path)]) == 0
    assert k.main(["round", "T-9", "--root", str(tmp_path)]) == 4


# ---------- review findings ----------

@pytest.mark.parametrize("text", ["Show author name in article list", "Authors page sorting"])
def test_author_is_not_security(text):
    assert "security" not in t.triage(text, story_points=1)["flags"]


@pytest.mark.parametrize("text", ["Add OAuth login", "authentication for admin", "Autorisierung prüfen",
                                  "authorize requests"])
def test_auth_words_are_security(text):
    assert "security" in t.triage(text)["flags"]


def test_blank_tests_command_is_config_error(tmp_path):
    (tmp_path / ".devconclave.toml").write_text('tests = "   "\n[tiers]\nstrong = ["claude:opus"]\n')
    with pytest.raises(k.ChecksError):
        k.run_tests(tmp_path)


def test_tail_must_be_positive(tmp_path):
    with pytest.raises(SystemExit):
        k.main(["tests", "--tail", "0", "--root", str(tmp_path)])


def test_corrupt_rounds_file(tmp_path):
    _config(tmp_path, "true")
    from providers import ticket_dir
    d = ticket_dir(tmp_path, "T-7")
    d.mkdir(parents=True)
    (d / "rounds.json").write_text("{}")
    with pytest.raises(k.ChecksError):
        k.next_round(tmp_path, "T-7")


def test_tests_timeout(tmp_path, monkeypatch):
    _config(tmp_path, "sleep 5")
    monkeypatch.setattr(k, "TEST_TIMEOUT", 0.2)
    r = k.run_tests(tmp_path)
    assert not r["passed"] and "timed out" in r["output"]


def test_checks_exit_code_5_without_config(tmp_path):
    assert k.main(["tests", "--root", str(tmp_path)]) == 5


def test_invalid_max_rounds(tmp_path):
    from providers import ConfigError, load_config
    f = tmp_path / "c.toml"
    f.write_text('[tiers]\nstrong = ["claude:opus"]\n[budget]\nmax_rounds = 0\n')
    with pytest.raises(ConfigError):
        load_config(f)
