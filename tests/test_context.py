import json
import subprocess

import pytest

import context as c


DIFF = """diff --git a/app.py b/app.py
--- a/app.py
+++ b/app.py
@@ -1 +1 @@
-x = 1
+x = 2
diff --git a/package-lock.json b/package-lock.json
--- a/package-lock.json
+++ b/package-lock.json
@@ -1 +1 @@
-{}
+{"a": 1}
diff --git a/uv.lock b/uv.lock
--- a/uv.lock
+++ b/uv.lock
@@ -1 +1 @@
-a
+b
"""


class FakeRunner:
    """Maps a command prefix (tuple) to (returncode, stdout)."""

    def __init__(self, responses):
        self.responses = responses
        self.calls = []

    def __call__(self, cmd, **kwargs):
        self.calls.append(cmd)
        for prefix, (rc, out) in self.responses.items():
            if tuple(cmd[: len(prefix)]) == prefix:
                return subprocess.CompletedProcess(cmd, rc, stdout=out, stderr="")
        return subprocess.CompletedProcess(cmd, 1, stdout="", stderr="unexpected")


# ---------- ticket keys ----------

@pytest.mark.parametrize("text,expected", [
    ("feature/SCRUM-42-upload", ["SCRUM-42"]),
    ("Closes #12 and fixes #7", ["#12", "#7"]),
    ("PROJ-1: thing, see PROJ-1 again", ["PROJ-1"]),
    ("utf-8 and sha-256 are no tickets", []),
    ("nothing here", []),
])
def test_ticket_keys(text, expected):
    assert c.ticket_keys(text) == expected


# ---------- diff filtering ----------

def test_filter_diff_drops_lockfiles():
    out, dropped = c.filter_diff(DIFF)
    assert "app.py" in out and "x = 2" in out
    assert "package-lock.json" not in out and "uv.lock" not in out
    assert dropped == ["package-lock.json", "uv.lock"]


def test_filter_diff_extra_patterns():
    out, dropped = c.filter_diff(DIFF, ["app.py"])
    assert "app.py" in dropped and "x = 2" not in out


def test_changed_files():
    assert c.changed_files(DIFF) == ["app.py", "package-lock.json", "uv.lock"]


# ---------- gathering ----------

def test_gather_pr(tmp_path):
    run = FakeRunner({
        ("gh", "pr", "view"): (0, json.dumps({"title": "Upload SCRUM-42", "body": "Closes #3",
                                              "url": "https://x/pr/5", "headRefName": "feature/SCRUM-42",
                                              "baseRefName": "main"})),
        ("gh", "pr", "diff"): (0, DIFF),
        ("gh", "pr", "checks"): (1, "tests\tfail\t1m\turl\n"),
        ("gh", "issue", "view"): (0, json.dumps({"title": "Upload story", "body": "AC: GIVEN ..."})),
    })
    data = c.gather(tmp_path, pr="5", runner=run)
    assert data["title"] == "Upload SCRUM-42"
    assert data["tickets"] == ["SCRUM-42", "#3"]
    assert data["issues"]["#3"]["title"] == "Upload story"
    assert "fail" in data["ci"]
    assert data["dropped"] == ["package-lock.json", "uv.lock"]


def test_gather_pr_without_checks(tmp_path):
    run = FakeRunner({
        ("gh", "pr", "view"): (0, json.dumps({"title": "t", "body": "", "url": "u",
                                              "headRefName": "h", "baseRefName": "main"})),
        ("gh", "pr", "diff"): (0, DIFF),
        ("gh", "pr", "checks"): (1, "no checks reported on the 'h' branch"),
    })
    data = c.gather(tmp_path, pr="5", runner=run)
    assert data["ci"].startswith("no checks")


def test_gather_branch(tmp_path):
    run = FakeRunner({
        ("git", "rev-parse", "--abbrev-ref"): (0, "fix/SCRUM-9-x\n"),
        ("git", "diff"): (0, DIFF),
        ("git", "log"): (0, "fix: thing\nfix: other\n"),
    })
    data = c.gather(tmp_path, base="main", runner=run)
    assert data["title"] == "fix/SCRUM-9-x"
    assert "fix: other" in data["body"]
    assert data["tickets"] == ["SCRUM-9"]
    assert data["ci"] == "not checked (local branch)"


def test_gather_fails_cleanly(tmp_path):
    run = FakeRunner({("gh", "pr", "view"): (1, "")})
    with pytest.raises(c.ContextError):
        c.gather(tmp_path, pr="99", runner=run)


# ---------- bundle ----------

def test_write_bundle(tmp_path):
    data = {"title": "T", "body": "B", "url": "u", "tickets": ["#3"], "ci": "pass",
            "issues": {"#3": {"title": "Story", "body": "AC"}}, "diff": DIFF, "files": ["app.py"],
            "dropped": ["uv.lock"]}
    out = c.write_bundle(tmp_path / "b", data)
    meta = (out / "meta.md").read_text(encoding="utf-8")
    assert "T" in meta and "Story" in meta and "uv.lock" in meta and "pass" in meta
    assert (out / "diff.patch").read_text(encoding="utf-8") == DIFF


def _git(*args, cwd):
    subprocess.run(["git", "-c", "user.email=t@t", "-c", "user.name=t", *args], cwd=cwd, check=True,
                   capture_output=True)


def test_work_dir_prefers_git_dir(tmp_path):
    _git("init", "-q", cwd=tmp_path)
    assert c.work_dir(tmp_path) == (tmp_path / ".git" / "devconclave").resolve()


def test_work_dir_of_worktree_is_shared_git_dir(tmp_path):
    main = tmp_path / "main"
    main.mkdir()
    _git("init", "-q", cwd=main)
    (main / "a.txt").write_text("a")
    _git("add", ".", cwd=main)
    _git("commit", "-qm", "a", cwd=main)
    _git("worktree", "add", "-q", str(tmp_path / "wt"), cwd=main)
    assert c.work_dir(tmp_path / "wt") == (main / ".git" / "devconclave").resolve()


SPECIAL = """diff --git a/my file.py b/my file.py
--- a/my file.py
+++ b/my file.py
@@ -1 +1 @@
-a
+b
diff --git "a/\\303\\244rger.py" "b/\\303\\244rger.py"
--- "a/\\303\\244rger.py"
+++ "b/\\303\\244rger.py"
@@ -1 +1 @@
-a
+b
diff --git a/old.py b/old.py
deleted file mode 100644
--- a/old.py
+++ /dev/null
@@ -1 +0,0 @@
-a
diff --git a/logo.png b/logo.png
Binary files a/logo.png and b/logo.png differ
"""


def test_changed_files_handles_spaces_quotes_deletions_binaries():
    assert c.changed_files(SPECIAL) == ["my file.py", "\u00e4rger.py", "old.py", "logo.png"]


def test_filter_diff_never_loses_sections():
    out, dropped = c.filter_diff(SPECIAL)
    assert dropped == [] and out == SPECIAL


def test_work_dir_without_git(tmp_path):
    assert c.work_dir(tmp_path) == tmp_path / ".devconclave-work"


def test_main_prints_summary(tmp_path, monkeypatch, capsys):
    run = FakeRunner({
        ("git", "rev-parse", "--abbrev-ref"): (0, "feature/x\n"),
        ("git", "diff"): (0, DIFF),
        ("git", "log"): (0, "feat: x\n"),
    })
    monkeypatch.setattr(c, "_default_runner", run)
    assert c.main(["review", "--root", str(tmp_path)]) == 0
    summary = json.loads(capsys.readouterr().out)
    assert summary["files"] == ["app.py"]
    assert (tmp_path / ".devconclave-work").exists()
    assert summary["bundle"].endswith("review-feature_x")
