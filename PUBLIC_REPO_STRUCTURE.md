# Public Repository Structure Draft

This draft is for a new clean NoStall repository, not for repairing the current
mixed `gemini_test` repository in place.

## Recommended First Commit

```text
nostall/
├── .gitignore
├── AI_MAP.md
├── LICENSE
├── README.md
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

## Source Mapping From Local Monorepo

Use these local files as source material, but do not copy the entire packages:

```text
no_stall/nl_cli/repair_cli_v01.py
no_stall/minis/auto_heal_mini/heal_core.py
no_stall/registries/error_repair_registry.py
no_stall/nl_cli/path_error_assist_v01.py
LICENSE
```

Important extraction note:

- `heal_core.py` contains both server-style monitoring code and the local
  `AutoHealEngine`. For the public minimal release, extract only the local CLI
  repair engine into `src/no_stall/repair/engine.py`.
- Avoid importing `requests` in the minimal CLI path unless server monitoring is
  intentionally added later.
- Prefer package name `no_stall` and project name `nostall` or `no-stall`.

## Why New Repository Instead Of Submodule Repair

A fresh repository makes the first public impression correct:

- The clone contains real source code.
- GitHub renders README immediately.
- AI agents get an explicit `AI_MAP.md`.
- The repo starts with a small, reviewable file set.
- Old mixed desktop artifacts become comparison data for the AI_MAP experiment,
  not cleanup debt inside the new project.

## Release Gate

Before publishing or Show HN:

```powershell
python -m compileall src tests
pytest -q
git status --short
```

Manual checks:

- GitHub root page renders README.
- `AI_MAP.md` is UTF-8 and readable.
- `git ls-files` contains no unrelated desktop scripts, audio files, generated
  reports, or secrets.
- Fresh clone can run `pip install -e .` and `nostall-repair --help`.
