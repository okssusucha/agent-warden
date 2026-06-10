# Contributing to agent-warden

Thanks for considering a contribution! Issues and PRs are welcome in English
or Japanese. / コントリビュート歓迎です。Issue・PRは英語でも日本語でもどうぞ。

## Development setup

```bash
git clone https://github.com/okssusucha/agent-warden
cd agent-warden
uv sync
uv run pytest    # the whole suite runs offline in <1s
uv run ruff check .
```

## Ground rules

- **Tests must run offline.** No API keys, no network. Mock remote providers
  with `respx`; use the `scripted` provider everywhere else.
- **The gate is sacred.** No code path may execute a tool without passing
  through `policy.evaluate` first. PRs that add bypasses will be rejected.
- **Never lose the audit trail.** Errors become trace events, not crashes.
- **Keep dependencies minimal** (pydantic / pyyaml / httpx).
- One behavior per PR, with a test that fails before and passes after.

## Releases (maintainers)

1. Bump `version` in `pyproject.toml` and `src/agent_warden/__init__.py`,
   add a CHANGELOG entry.
2. `git tag v0.x.0 && git push --tags` — `release.yml` publishes to PyPI via
   trusted publishing.
