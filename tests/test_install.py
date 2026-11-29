import subprocess
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
import install  # noqa: E402


def test_installs_core_and_skills(tmp_path):
    (tmp_path / ".copilot").mkdir()
    install.install(home=tmp_path, targets="auto")
    core = tmp_path / ".devconclave"
    assert (core / "scripts" / "providers.py").exists()
    assert (core / "templates" / "review-task.md").exists()
    assert not list(core.rglob("__pycache__"))
    for base in (tmp_path / ".agents" / "skills", tmp_path / ".copilot" / "skills"):
        skill = (base / "devconclave-review" / "SKILL.md").read_text()
        assert "name: devconclave-review" in skill
        assert "${CLAUDE_PLUGIN_ROOT}" not in skill
        assert str(core) in skill
    assert not (tmp_path / ".gemini").exists()  # only targets that exist (plus .agents)


def test_installed_scripts_run(tmp_path):
    install.install(home=tmp_path, targets="agents")
    out = subprocess.run([sys.executable, str(tmp_path / ".devconclave" / "scripts" / "triage.py"), "--help"],
                         capture_output=True, text=True)
    assert out.returncode == 0


def test_does_not_overwrite_foreign_skill(tmp_path):
    foreign = tmp_path / ".agents" / "skills" / "devconclave-review"
    foreign.mkdir(parents=True)
    (foreign / "SKILL.md").write_text("someone else's")
    with pytest.raises(install.InstallError):
        install.install(home=tmp_path, targets="agents")
    assert (foreign / "SKILL.md").read_text() == "someone else's"


def test_reinstall_updates(tmp_path):
    install.install(home=tmp_path, targets="agents")
    install.install(home=tmp_path, targets="agents")
    assert (tmp_path / ".agents" / "skills" / "devconclave-develop" / "SKILL.md").exists()


def test_uninstall_removes_only_own_files(tmp_path):
    other = tmp_path / ".agents" / "skills" / "other-skill"
    other.mkdir(parents=True)
    install.install(home=tmp_path, targets="agents")
    install.uninstall(home=tmp_path)
    assert not (tmp_path / ".devconclave").exists()
    assert not (tmp_path / ".agents" / "skills" / "devconclave-review").exists()
    assert other.exists()


def test_dry_run_changes_nothing(tmp_path, capsys):
    install.install(home=tmp_path, targets="agents", dry_run=True)
    assert not (tmp_path / ".devconclave").exists()
    assert "devconclave-review" in capsys.readouterr().out


def test_unknown_target(tmp_path):
    with pytest.raises(install.InstallError):
        install.install(home=tmp_path, targets="emacs")


def test_copilot_hint(tmp_path, capsys):
    (tmp_path / ".copilot").mkdir()
    install.install(home=tmp_path, targets="auto")
    assert "--add-dir ~/.devconclave" in capsys.readouterr().out
