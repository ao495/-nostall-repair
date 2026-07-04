# AI_MAP

Purpose: help AI coding agents and human visitors understand the repository in
under one minute.

## Project Goal

NoStall is a small Python CLI for auditable developer-environment repair. It
does not try to silently mutate a project. It records the detected failure, the
chosen strategy, every attempted step, verification results, and the fallback
path when the first repair fails.

## Current Public Surface

- CLI command: `nostall-repair`
- Main user workflow: repair a local CLI/test failure
- First target failure: missing `pytest`
- Secondary target failure: wrong or moved test path
- Output modes: human text, JSON, Markdown repair log

## File Map

```text
.
├── README.md
├── AI_MAP.md
├── LICENSE
├── pyproject.toml
├── src/
│   └── no_stall/
│       ├── __init__.py
│       ├── cli/
│       │   ├── __init__.py
│       │   └── repair_cli.py
│       ├── repair/
│       │   ├── __init__.py
│       │   ├── engine.py
│       │   ├── registry.py
│       │   └── path_error.py
│       └── reports/
│           ├── __init__.py
│           └── markdown.py
└── tests/
    ├── test_repair_cli.py
    ├── test_repair_engine.py
    └── test_path_error.py
```

## Module Responsibilities

- `src/no_stall/cli/repair_cli.py`: argparse entrypoint for `nostall-repair`.
- `src/no_stall/repair/engine.py`: strategy selection, execution, scoring,
  fallback, and verification.
- `src/no_stall/repair/registry.py`: deterministic repair templates. Keep this
  declarative when possible.
- `src/no_stall/repair/path_error.py`: ranks nearby paths and builds safe rerun
  commands.
- `src/no_stall/reports/markdown.py`: human-readable decision logs.
- `tests/`: pytest coverage for CLI behavior, dry-run behavior, fallback
  behavior, and path suggestions.

## What Not To Include

- Local `.env`, cookies, API keys, config files, or private logs.
- `build/`, `dist/`, `__pycache__/`, `.pytest_cache/`, generated reports, or
  temporary outputs.
- Desktop utilities unrelated to NoStall.
- Excel QA tooling, research dashboards, or experimental agent populations in
  the first public minimal release.

## Safe Change Rules

- Prefer deterministic strategies over LLM-generated shell commands.
- Default to dry-run examples in docs.
- Any command that mutates the environment must have a verification step.
- Fallback decisions must be visible in JSON and Markdown output.
- Keep stdout machine-readable when JSON mode is requested.

## First Release Checklist

- `python -m compileall src tests`
- `pytest -q`
- `nostall-repair repair missing_pytest --dry-run --json`
- Confirm `git status --short` contains only intended source and docs.
- Confirm no secrets: `.env`, `cookies.txt`, `api`, `token`, `key`, logs.
