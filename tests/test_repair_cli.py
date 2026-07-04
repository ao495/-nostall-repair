from __future__ import annotations

import json

from no_stall.cli import repair_cli


def test_repair_cli_json_dry_run(tmp_path, monkeypatch, capsys):
    monkeypatch.setattr(
        "no_stall.repair.engine.RepairEngine.check_venv_exists",
        lambda self, cwd=None: True,
    )
    monkeypatch.setattr(
        "no_stall.repair.engine.RepairEngine.check_venv_health",
        lambda self, cwd=None: "healthy",
    )
    monkeypatch.setattr(
        "no_stall.repair.engine.RepairEngine.get_pip_list",
        lambda self, cwd=None: [],
    )
    monkeypatch.setattr(
        "no_stall.repair.engine.RepairEngine._git_status_porcelain",
        lambda self, cwd: "",
    )

    exit_code = repair_cli.main(
        [
            "repair",
            "missing_pytest",
            "--cwd",
            str(tmp_path),
            "--error-output",
            "ModuleNotFoundError: No module named 'pytest'",
            "--dry-run",
            "--json",
        ]
    )
    payload = json.loads(capsys.readouterr().out)

    assert exit_code == 0
    assert payload["strategy_name"] == "direct_install_strategy"
    assert payload["success"] is True
