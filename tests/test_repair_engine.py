from __future__ import annotations

from no_stall.repair.engine import RepairEngine


def test_missing_pytest_dry_run_uses_direct_install_when_venv_is_healthy(tmp_path, monkeypatch):
    (tmp_path / ".venv" / "Scripts").mkdir(parents=True)
    (tmp_path / ".venv" / "Scripts" / "python.exe").write_text("", encoding="utf-8")
    (tmp_path / ".venv" / "Lib").mkdir(parents=True)

    engine = RepairEngine()
    monkeypatch.setattr(engine, "check_venv_health", lambda cwd=None: "healthy")
    monkeypatch.setattr(engine, "get_pip_list", lambda cwd=None: [])
    monkeypatch.setattr(engine, "_git_status_porcelain", lambda cwd: "")

    result = engine.repair(
        "missing_pytest",
        "ModuleNotFoundError: No module named 'pytest'",
        cwd=tmp_path,
        dry_run=True,
    )

    assert result["success"] is True
    assert result["strategy_name"] == "direct_install_strategy"
    assert result["steps"][0]["cmd"] == "python -m pip install pytest"
    assert result["details"]["primary_check_success"] is True
    assert result["fallback_used"] is False


def test_missing_pytest_falls_back_to_requirements_when_first_attempt_scores_low(
    tmp_path,
    monkeypatch,
):
    (tmp_path / "requirements.txt").write_text("pytest\n", encoding="utf-8")
    engine = RepairEngine()
    monkeypatch.setattr(engine, "check_venv_exists", lambda cwd=None: True)
    monkeypatch.setattr(engine, "check_venv_health", lambda cwd=None: "healthy")
    monkeypatch.setattr(engine, "get_pip_list", lambda cwd=None: [])
    monkeypatch.setattr(engine, "_git_status_porcelain", lambda cwd: "")

    calls: list[str] = []

    def fake_run_command(command, context, *, timeout=30):
        command_text = engine._display_command(command)
        calls.append(command_text)
        if "pip install pytest" in command_text:
            return {"success": False, "stdout": "", "stderr": "install failed", "returncode": 1}
        return {"success": True, "stdout": "ok", "stderr": "", "returncode": 0}

    monkeypatch.setattr(engine, "run_command", fake_run_command)

    result = engine.repair(
        "missing_pytest",
        "ModuleNotFoundError: No module named 'pytest'",
        cwd=tmp_path,
        fallback_enabled=True,
        success_threshold=0.8,
    )

    assert result["success"] is True
    assert result["fallback_used"] is True
    assert [attempt["strategy_name"] for attempt in result["all_attempts"]] == [
        "direct_install_strategy",
        "requirements_install_strategy",
    ]
    assert any("pip install -r requirements.txt" in call for call in calls)


def test_unknown_error_type_returns_structured_failure(tmp_path, monkeypatch):
    engine = RepairEngine()
    monkeypatch.setattr(engine, "get_pip_list", lambda cwd=None: [])
    monkeypatch.setattr(engine, "_git_status_porcelain", lambda cwd: "")

    result = engine.repair("not_registered", cwd=tmp_path, dry_run=True)

    assert result["success"] is False
    assert result["error"] == "Unknown error type: not_registered"
    assert result["decision_log"]["decision"]["selected_strategy"] == ""
