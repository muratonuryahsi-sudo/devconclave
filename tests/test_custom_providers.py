import json
import subprocess
import threading
from http.server import BaseHTTPRequestHandler, HTTPServer

import pytest

import providers as p


@pytest.fixture(autouse=True)
def all_clis_installed(monkeypatch):
    monkeypatch.setattr(p.shutil, "which", lambda name: f"/usr/local/bin/{name}")


class FakeAPI(BaseHTTPRequestHandler):
    """Minimal OpenAI-compatible /chat/completions endpoint."""
    requests = []
    reply = {"choices": [{"message": {"content": "looks fine"}}],
             "usage": {"prompt_tokens": 120, "completion_tokens": 7}}
    status = 200

    def do_POST(self):
        body = json.loads(self.rfile.read(int(self.headers["Content-Length"])))
        FakeAPI.requests.append({"path": self.path, "auth": self.headers.get("Authorization"), "body": body})
        self.send_response(FakeAPI.status)
        self.send_header("Content-Type", "application/json")
        self.end_headers()
        self.wfile.write(json.dumps(FakeAPI.reply).encode())

    def log_message(self, *a):
        pass


@pytest.fixture
def api():
    FakeAPI.requests, FakeAPI.status = [], 200
    FakeAPI.reply = {"choices": [{"message": {"content": "looks fine"}}],
                     "usage": {"prompt_tokens": 120, "completion_tokens": 7}}
    srv = HTTPServer(("127.0.0.1", 0), FakeAPI)
    threading.Thread(target=srv.serve_forever, daemon=True).start()
    yield f"http://127.0.0.1:{srv.server_port}/v1"
    srv.shutdown()


def _project(tmp_path, toml):
    (tmp_path / ".devconclave.toml").write_text(toml, encoding="utf-8")
    return p.load_config(tmp_path / ".devconclave.toml")


def test_openai_compatible_provider(tmp_path, api, monkeypatch):
    monkeypatch.setenv("DEEPSEEK_API_KEY", "sk-test")
    cfg = _project(tmp_path, f'''
[providers.deepseek]
type = "openai"
base_url = "{api}"
api_key_env = "DEEPSEEK_API_KEY"

[tiers]
independent = ["deepseek:deepseek-chat"]
''')
    res = p.call("independent", "Review this", [], cfg, tmp_path)
    assert res.text == "looks fine" and res.target.provider == "deepseek"
    req = FakeAPI.requests[0]
    assert req["path"] == "/v1/chat/completions"
    assert req["auth"] == "Bearer sk-test"
    assert req["body"]["model"] == "deepseek-chat"
    assert "Review this" in req["body"]["messages"][-1]["content"]
    log = (tmp_path / ".devconclave" / "calls.csv").read_text().splitlines()
    assert log[-1].endswith(",120,7")


def test_openai_missing_key_falls_back(tmp_path, api, monkeypatch):
    monkeypatch.delenv("GROK_KEY", raising=False)
    cfg = _project(tmp_path, f'''
[providers.grok]
type = "openai"
base_url = "{api}"
api_key_env = "GROK_KEY"

[tiers]
independent = ["grok:grok-4", "copilot:auto"]
''')
    run = lambda cmd, **kw: subprocess.CompletedProcess(cmd, 0, "copilot says ok", "")
    res = p.call("independent", "R", [], cfg, tmp_path, runner=run)
    assert res.target.provider == "copilot"
    assert FakeAPI.requests == []
    assert "GROK_KEY" in (tmp_path / ".devconclave" / "calls.csv").read_text()


def test_openai_without_key_for_local_server(tmp_path, api):
    cfg = _project(tmp_path, f'''
[providers.local]
type = "openai"
base_url = "{api}"

[tiers]
cheap = ["local:qwen3:8b"]
''')
    assert p.call("cheap", "R", [], cfg, tmp_path).target.model == "qwen3:8b"
    assert FakeAPI.requests[0]["auth"] is None


def test_openai_http_error_and_empty_answer(tmp_path, api, monkeypatch):
    monkeypatch.setenv("K", "x")
    cfg = _project(tmp_path, f'''
[providers.a]
type = "openai"
base_url = "{api}"
api_key_env = "K"

[tiers]
independent = ["a:m1", "a:m2"]
''')
    FakeAPI.status = 429
    with pytest.raises(p.AllProvidersFailed) as e:
        p.call("independent", "R", [], cfg, tmp_path)
    assert "429" in str(e.value)
    FakeAPI.status, FakeAPI.reply = 200, {"choices": [{"message": {"content": "  "}}]}
    with pytest.raises(p.AllProvidersFailed):
        p.call("independent", "R", [], cfg, tmp_path)


def test_api_key_never_in_config(tmp_path):
    f = tmp_path / "c.toml"
    f.write_text('[providers.x]\ntype = "openai"\nbase_url = "https://x"\napi_key = "sk-secret"\n'
                 '[tiers]\nstrong = ["x:m"]\n')
    with pytest.raises(p.ConfigError) as e:
        p.load_config(f)
    assert "api_key_env" in str(e.value)


def test_plain_http_only_for_localhost(tmp_path):
    f = tmp_path / "c.toml"
    f.write_text('[providers.x]\ntype = "openai"\nbase_url = "http://evil.example.com/v1"\n'
                 '[tiers]\nstrong = ["x:m"]\n')
    with pytest.raises(p.ConfigError):
        p.load_config(f)


def test_command_provider(tmp_path):
    cfg = _project(tmp_path, '''
[providers.qwen]
type = "command"
command = ["qwen", "-p", "{prompt}", "--model", "{model}"]

[tiers]
cheap = ["qwen:qwen3-coder"]
''')
    calls = []

    def run(cmd, **kw):
        calls.append((cmd, kw))
        return subprocess.CompletedProcess(cmd, 0, "fine", "")

    assert p.call("cheap", "Check this", [], cfg, tmp_path, runner=run).text == "fine"
    cmd, kw = calls[0]
    assert cmd[0].endswith("qwen") and cmd[3:] == ["--model", "qwen3-coder"]
    assert "Check this" in cmd[2]
    assert tmp_path not in __import__("pathlib").Path(kw["cwd"]).parents


def test_command_provider_prompt_file(tmp_path):
    cfg = _project(tmp_path, '''
[providers.tool]
type = "command"
command = ["tool", "--input", "{prompt_file}"]

[tiers]
cheap = ["tool:default"]
''')
    seen = {}

    def run(cmd, **kw):
        seen["content"] = open(cmd[2], encoding="utf-8").read()
        return subprocess.CompletedProcess(cmd, 0, "ok", "")

    p.call("cheap", "Long task", [], cfg, tmp_path, runner=run)
    assert "Long task" in seen["content"]


@pytest.mark.parametrize("toml", [
    '[providers.x]\ntype = "command"\ncommand = "qwen -p"\n[tiers]\nstrong = ["x:m"]\n',
    '[providers.x]\ntype = "command"\ncommand = ["qwen", "-p"]\n[tiers]\nstrong = ["x:m"]\n',
    '[providers.x]\ntype = "magic"\n[tiers]\nstrong = ["x:m"]\n',
    '[providers.claude]\ntype = "command"\ncommand = ["x", "{prompt}"]\n[tiers]\nstrong = ["claude:m"]\n',
])
def test_invalid_custom_providers(tmp_path, toml):
    f = tmp_path / "c.toml"
    f.write_text(toml)
    with pytest.raises(p.ConfigError):
        p.load_config(f)


def test_unknown_provider_in_tier_still_rejected(tmp_path):
    f = tmp_path / "c.toml"
    f.write_text('[tiers]\nstrong = ["deepseek:chat"]\n')
    with pytest.raises(p.ConfigError):
        p.load_config(f)


# ---------- review findings ----------

@pytest.mark.parametrize("url", ["http://localhost@evil.example/v1", "http://localhost.evil.example/v1",
                                 "http://127.0.0.1.evil.example/v1", "https://user:pw@api.example.com/v1",
                                 "ftp://localhost/v1"])
def test_base_url_tricks_rejected(tmp_path, url):
    f = tmp_path / "c.toml"
    f.write_text(f'[providers.x]\ntype = "openai"\nbase_url = "{url}"\n[tiers]\nstrong = ["x:m"]\n')
    with pytest.raises(p.ConfigError):
        p.load_config(f)


@pytest.mark.parametrize("url", ["http://localhost:11434/v1", "http://127.0.0.1:1234/v1", "http://[::1]:8080/v1",
                                 "https://api.deepseek.com/v1"])
def test_base_url_allowed(tmp_path, url):
    f = tmp_path / "c.toml"
    f.write_text(f'[providers.x]\ntype = "openai"\nbase_url = "{url}"\n[tiers]\nstrong = ["x:m"]\n')
    p.load_config(f)


def test_placeholders_in_prompt_are_not_replaced(tmp_path):
    cfg = _project(tmp_path, '''
[providers.qwen]
type = "command"
command = ["qwen", "-p", "{prompt}", "--model", "{model}"]

[tiers]
cheap = ["qwen:qwen3-coder"]
''')
    seen = []
    run = lambda cmd, **kw: seen.append(cmd) or subprocess.CompletedProcess(cmd, 0, "ok", "")
    p.call("cheap", "Check the {model} and {prompt_file} placeholders", [], cfg, tmp_path, runner=run)
    assert "Check the {model} and {prompt_file} placeholders" in seen[0][2]


@pytest.mark.parametrize("reply", [
    {"choices": [{"message": {"content": [{"text": "ok"}]}}]},
    {"choices": [{"message": {"content": "ok"}}], "usage": []},
    {"choices": "nope"},
])
def test_odd_api_answers_fall_back(tmp_path, api, reply):
    FakeAPI.reply = reply
    cfg = _project(tmp_path, f'''
[providers.a]
type = "openai"
base_url = "{api}"

[tiers]
independent = ["a:m", "copilot:auto"]
''')
    run = lambda cmd, **kw: subprocess.CompletedProcess(cmd, 0, "copilot ok", "")
    res = p.call("independent", "R", [], cfg, tmp_path, runner=run)
    assert res.text in ("ok", "copilot ok")


def test_relative_command_path_is_resolved(tmp_path, monkeypatch):
    monkeypatch.setattr(p.shutil, "which", lambda name: None)
    (tmp_path / "bin").mkdir()
    tool = tmp_path / "bin" / "tool"
    tool.write_text("#!/bin/sh\necho ok\n")
    tool.chmod(0o755)
    monkeypatch.chdir(tmp_path)
    cfg = _project(tmp_path, '[providers.t]\ntype = "command"\ncommand = ["./bin/tool", "{prompt}"]\n'
                             '[tiers]\ncheap = ["t:x"]\n')
    seen = []
    run = lambda cmd, **kw: seen.append(cmd) or subprocess.CompletedProcess(cmd, 0, "ok", "")
    p.call("cheap", "R", [], cfg, tmp_path, runner=run)
    assert seen[0][0] == str(tool.resolve())


@pytest.mark.parametrize("value", ["[]", "false", '"x"'])
def test_falsy_providers_value_rejected(tmp_path, value):
    f = tmp_path / "c.toml"
    f.write_text(f'providers = {value}\n[tiers]\nstrong = ["claude:opus"]\n')
    with pytest.raises(p.ConfigError):
        p.load_config(f)
