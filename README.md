# NoStall

NoStall is an experimental developer CLI that turns a broken command into an
auditable repair loop.

It is intentionally small: detect the failure, choose a repair strategy, run the
least risky action first, verify the result, and write down what happened.

## Example

```text
ModuleNotFoundError: No module named 'pytest'
  -> direct install failed
  -> fallback restored pip
  -> pytest works again
```

## What It Does

NoStall currently focuses on local development failures such as missing Python
test dependencies and wrong test paths.

The repair loop is:

1. Detect the error type.
2. Build local context.
3. Select a repair strategy.
4. Execute the first safe strategy.
5. Verify the result.
6. Fall back to the next strategy if needed.
7. Write a human-readable decision log.

## Quick Start

```powershell
python -m venv .venv
.\.venv\Scripts\activate
pip install -e .
```

Run a dry-run repair:

```powershell
nostall-repair repair missing_pytest `
  --error-output "ModuleNotFoundError: No module named 'pytest'" `
  --dry-run
```

Run with JSON output:

```powershell
nostall-repair repair missing_pytest `
  --error-output "ModuleNotFoundError: No module named 'pytest'" `
  --json
```

## Supported Repair Types

- `missing_pytest`: recover from `ModuleNotFoundError: No module named 'pytest'`
- `path_error`: suggest nearby test paths when a requested path does not exist
- `permission_denied`: identify inaccessible temp paths for manual review
- `syntax_error`: route parse failures to manual review
- `assertion_error`: extract the focused failing test for a fix plan

## Repository Map

See [AI_MAP.md](AI_MAP.md) for the short AI-readable map of the codebase.

## Project Status

This is a public clean-room packaging draft for NoStall. The intended first
release should include only the CLI repair core, tests, README, AI_MAP, and
license. Research dashboards, Excel tooling, local logs, generated outputs,
desktop utilities, and private configuration files should stay out of this
repository.

## License

MIT
