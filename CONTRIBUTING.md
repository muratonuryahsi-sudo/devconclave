# Contributing

- Tests: `uv venv .venv && uv pip install pytest && .venv/bin/python -m pytest`
- Run `claude plugin validate .` before a pull request.
- **Every merge to `main` that changes skills, agents, templates or scripts bumps the version** in `.claude-plugin/plugin.json` (and `pyproject.toml`). Claude Code only updates installed plugins when the version changes.
