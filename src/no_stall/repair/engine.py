from __future__ import annotations

import os
import shlex
import subprocess
import sys
import time
from datetime import datetime
from pathlib import Path
from typing import Any

from no_stall.repair.path_error import build_path_error_assist
from no_stall.repair.registry import REPAIR_TEMPLATES
from no_stall.reports.markdown import generate_markdown_report


class RepairEngine:
    """Registry-based one-shot repair engine for local developer failures."""

    def __init__(self, templates: dict[str, Any] | None = None):
        self.templates = templates or REPAIR_TEMPLATES
        self.execution_log: list[dict[str, Any]] = []

    def build_context(
        self,
        error_type: str,
        error_output: str,
        *,
        cwd: str | Path | None = None,
        command: list[str] | None = None,
        input_path: str = "",
        dry_run: bool = False,
    ) -> dict[str, Any]:
        cwd_path = Path(cwd).resolve() if cwd is not None else Path.cwd().resolve()
        command_tokens = list(command or [])
        path_text = input_path or self._extract_input_path(command_tokens)
        python_executable = self._resolve_python_executable(cwd_path)
        return {
            "cwd": str(cwd_path),
            "python_executable": python_executable,
            "error_type": error_type,
            "error_output": error_output,
            "command": command_tokens,
            "input_path": path_text,
            "has_input_path": bool(path_text),
            "dry_run": bool(dry_run),
            "venv_exists": self.check_venv_exists(cwd_path),
            "venv_broken_likely": self.check_venv_health(cwd_path) == "broken",
            "requirements_exists": (cwd_path / "requirements.txt").exists(),
            "python_version": sys.version,
            "pip_list": self.get_pip_list(cwd_path),
            "git_status_before": self._git_status_porcelain(cwd_path),
        }

    def check_venv_exists(self, cwd: Path | None = None) -> bool:
        base = cwd or Path.cwd()
        return (base / "venv").exists() or (base / ".venv").exists()

    def check_venv_health(self, cwd: Path | None = None) -> str:
        base = cwd or Path.cwd()
        existing_venv = next(
            (path for path in [base / ".venv", base / "venv"] if path.exists()),
            None,
        )
        if existing_venv is not None:
            scripts_python = existing_venv / "Scripts" / "python.exe"
            bin_python = existing_venv / "bin" / "python"
            lib_dir = existing_venv / "Lib"
            posix_lib_dir = existing_venv / "lib"
            if not (scripts_python.exists() or bin_python.exists()):
                return "broken"
            if not (lib_dir.exists() or posix_lib_dir.exists()):
                return "broken"

        python_executable = self._resolve_python_executable(base)
        result = self.run_command(
            [python_executable, "-c", "import sys"],
            {"cwd": str(base), "python_executable": python_executable},
            timeout=5,
        )
        return "healthy" if result["success"] else "broken"

    def get_pip_list(self, cwd: Path | None = None) -> list[str]:
        base = cwd or Path.cwd()
        python_executable = self._resolve_python_executable(base)
        result = self.run_command(
            [python_executable, "-m", "pip", "list", "--format=freeze"],
            {"cwd": str(base), "python_executable": python_executable},
            timeout=10,
        )
        if not result["success"]:
            return []
        return [line.strip() for line in result["stdout"].splitlines() if line.strip()]

    def select_strategy(
        self,
        strategies: list[dict[str, Any]],
        context: dict[str, Any],
    ) -> dict[str, Any] | None:
        valid = [
            strategy
            for strategy in strategies
            if self.evaluate_precondition(strategy.get("precondition", {}), context)
        ]
        candidates = valid or list(strategies)
        if not candidates:
            return None
        return sorted(candidates, key=lambda row: int(row.get("priority", 999)))[0]

    def get_rejection_reason(
        self,
        precondition: dict[str, Any],
        context: dict[str, Any],
    ) -> dict[str, dict[str, Any]]:
        reason: dict[str, dict[str, Any]] = {}
        for key, required_value in precondition.items():
            actual_value = context.get(key)
            if actual_value != required_value:
                reason[key] = {"required": required_value, "actual": actual_value}
        return reason

    def evaluate_precondition(self, precondition: dict[str, Any], context: dict[str, Any]) -> bool:
        return all(
            context.get(key) == required_value
            for key, required_value in precondition.items()
        )

    def execute_strategy(self, strategy: dict[str, Any], context: dict[str, Any]) -> dict[str, Any]:
        step_results: list[dict[str, Any]] = []
        for step in strategy.get("steps", []):
            result = self.run_step(step, context)
            step_results.append(
                {
                    "step_name": step.get("name", ""),
                    "cmd": self._display_command(step.get("cmd", step.get("action", ""))),
                    "success": result["success"],
                    "stdout": result.get("stdout", ""),
                    "stderr": result.get("stderr", ""),
                    "returncode": result.get("returncode"),
                    "data": result.get("data"),
                }
            )
            if not result["success"] and step.get("expect") == "success":
                break

        verify_result = self.verify_strategy(strategy, step_results, context)
        return {
            "strategy_name": strategy.get("name", ""),
            "precondition_used": strategy.get("precondition", {}),
            "hypothesis": strategy.get("hypothesis", ""),
            "expected_effect": strategy.get("expected_effect", ""),
            "risk": strategy.get("risk", ""),
            "steps": step_results,
            "verify": verify_result,
            "details": verify_result["details"],
            "score": verify_result["score"],
            "confidence": verify_result["confidence"],
            "success": verify_result["score"] > 0.5,
        }

    def run_step(self, step: dict[str, Any], context: dict[str, Any]) -> dict[str, Any]:
        action = str(step.get("action", "")).strip()
        if action == "path_error_assist":
            return self._run_path_error_assist(context)
        command = step.get("cmd")
        if context.get("dry_run"):
            return {
                "success": True,
                "stdout": f"dry_run: {self._display_command(command)}",
                "stderr": "",
                "returncode": 0,
            }
        return self.run_command(command, context)

    def run_command(
        self,
        command: Any,
        context: dict[str, Any],
        *,
        timeout: int = 30,
    ) -> dict[str, Any]:
        if not command:
            return {"success": True, "stdout": "", "stderr": "", "returncode": 0}
        if isinstance(command, str):
            command_tokens = shlex.split(command, posix=(os.name != "nt"))
        else:
            command_tokens = [str(token) for token in command]
        python_executable = str(context.get("python_executable") or "python")
        if command_tokens and command_tokens[0].lower() in {"python", "python.exe"}:
            command_tokens[0] = python_executable
        try:
            completed = subprocess.run(
                command_tokens,
                cwd=str(context.get("cwd") or Path.cwd()),
                capture_output=True,
                text=True,
                encoding="utf-8",
                errors="replace",
                timeout=timeout,
                check=False,
            )
            return {
                "success": completed.returncode == 0,
                "stdout": completed.stdout,
                "stderr": completed.stderr,
                "returncode": int(completed.returncode),
            }
        except subprocess.TimeoutExpired:
            return {"success": False, "stdout": "", "stderr": "Command timeout", "returncode": -1}
        except Exception as exc:
            return {"success": False, "stdout": "", "stderr": str(exc), "returncode": -1}

    def verify_strategy(
        self,
        strategy: dict[str, Any],
        step_results: list[dict[str, Any]],
        context: dict[str, Any],
    ) -> dict[str, Any]:
        verify_config = strategy.get("verify", {})
        primary = verify_config.get("primary")
        primary_result = self._run_primary_check(primary, step_results, context)
        error_resolved = 1.0 if primary_result["success"] else 0.0
        command_completed = 1.0 if all(row["success"] for row in step_results) else 0.0
        secondary_results = [
            (
                {
                    "success": True,
                    "stdout": f"dry_run: {self._display_command(cmd)}",
                    "stderr": "",
                    "returncode": 0,
                }
                if context.get("dry_run")
                else self.run_command(cmd, context)
            )
            for cmd in verify_config.get("secondary", [])
            if cmd
        ]
        secondary_pass_count = sum(1 for row in secondary_results if row["success"])
        blast_ok = self.check_blast_radius(verify_config, context)
        score = min(error_resolved, command_completed, blast_ok)
        secondary_ratio = (
            secondary_pass_count / len(secondary_results)
            if secondary_results
            else 0.0
        )
        confidence = score * (0.7 + 0.3 * secondary_ratio)
        return {
            "score": score,
            "confidence": confidence,
            "details": {
                "error_resolved": error_resolved,
                "command_completed": command_completed,
                "blast_ok": blast_ok,
                "secondary_pass": secondary_pass_count,
                "secondary_total": len(secondary_results),
                "primary_check_cmd": self._display_command(primary),
                "primary_check_success": primary_result["success"],
                "primary_stdout_tail": primary_result.get("stdout", "")[-300:],
                "primary_stderr_tail": primary_result.get("stderr", "")[-300:],
            },
        }

    def check_blast_radius(self, verify_config: dict[str, Any], context: dict[str, Any]) -> float:
        blast_check = str(verify_config.get("blast_check", "minimal"))
        if blast_check == "minimal":
            return 1.0
        if blast_check == "git_status_unchanged":
            before = context.get("git_status_before", "")
            after = self._git_status_porcelain(Path(context["cwd"]))
            return 1.0 if before == after else 0.5
        return 0.0

    def repair(
        self,
        error_type: str,
        error_output: str = "",
        *,
        cwd: str | Path | None = None,
        command: list[str] | None = None,
        input_path: str = "",
        dry_run: bool = False,
        fallback_enabled: bool = False,
        success_threshold: float = 0.8,
    ) -> dict[str, Any]:
        started_at = time.time()
        context = self.build_context(
            error_type,
            error_output,
            cwd=cwd,
            command=command,
            input_path=input_path,
            dry_run=dry_run,
        )
        template = self.templates.get(error_type)
        if not template:
            return self._failure_result(error_type, error_output, context, "Unknown error type")

        strategies = template.get("strategies", [])
        strategy = self.select_strategy(strategies, context)
        if not strategy:
            return self._failure_result(
                error_type,
                error_output,
                context,
                "No valid strategy found",
            )

        decision_log = self._build_decision_log(
            error_type=error_type,
            error_output=error_output,
            strategies=strategies,
            selected_strategy=strategy,
            context=context,
        )
        attempts: list[dict[str, Any]] = []
        for attempt_index, attempt_strategy in enumerate(
            self._strategy_attempt_order(strategies, strategy),
            1,
        ):
            result = self.execute_strategy(attempt_strategy, context)
            result["attempt_index"] = attempt_index
            result["error_type"] = error_type
            result["category"] = template.get("category", "")
            attempts.append(result)
            if result.get("score", 0.0) >= success_threshold:
                break
            if not fallback_enabled:
                break

        result = dict(attempts[-1])
        result["all_attempts"] = [dict(attempt) for attempt in attempts]
        result["fallback_used"] = len(attempts) > 1
        result["success_threshold"] = success_threshold
        decision_log["execution"] = {
            "strategy_name": result.get("strategy_name", ""),
            "steps": result.get("steps", []),
            "attempts": result["all_attempts"],
        }
        decision_log["verification"] = result.get("verify", {})
        decision_log["judgment"] = {
            "decision_correct": bool(result.get("success")),
            "alternative_would_succeed": "not_tested",
            "risk_assessment": strategy.get("risk", "unknown"),
        }
        result["decision_log"] = decision_log
        result["duration_sec"] = round(time.time() - started_at, 3)
        self.execution_log.append(decision_log)
        return result

    def write_markdown_report(
        self,
        result: dict[str, Any],
        *,
        log_dir: str | Path | None = None,
    ) -> Path:
        decision_log = result.get("decision_log", {})
        context = decision_log.get("context_snapshot", {}) if isinstance(decision_log, dict) else {}
        error_type = str(result.get("error_type") or decision_log.get("error_type") or "repair")
        base_dir = (
            Path(log_dir)
            if log_dir is not None
            else Path(context.get("cwd") or Path.cwd()) / ".nostall" / "logs"
        )
        base_dir.mkdir(parents=True, exist_ok=True)
        stamp = datetime.now().strftime("%Y%m%d_%H%M%S")
        path = base_dir / f"repair_{error_type}_{stamp}.md"
        path.write_text(generate_markdown_report(result), encoding="utf-8")
        return path

    def print_repair_result(self, result: dict[str, Any], *, markdown_path: str = "") -> None:
        details = result.get("details", {})
        print("[NoStall Repair]")
        print(f"strategy: {result.get('strategy_name', '')}")
        print(f"success: {result.get('success', False)}")
        print(f"score: {float(result.get('score', 0.0)):.2f}")
        print(f"confidence: {float(result.get('confidence', 0.0)):.2f}")
        print(f"error_resolved: {float(details.get('error_resolved', 0.0)):.2f}")
        print(f"command_completed: {float(details.get('command_completed', 0.0)):.2f}")
        print(f"blast_ok: {float(details.get('blast_ok', 0.0)):.2f}")
        print(f"primary_check: {details.get('primary_check_cmd', '')}")
        for index, step in enumerate(result.get("steps", []), 1):
            marker = "PASS" if step.get("success") else "FAIL"
            print(f"step_{index}: {step.get('step_name', '')} {marker}")
            if not step.get("success") and step.get("stderr"):
                print(f"step_{index}_stderr: {str(step['stderr'])[:200]}")
        if markdown_path:
            print(f"markdown_log: {markdown_path}")

    def _failure_result(
        self,
        error_type: str,
        error_output: str,
        context: dict[str, Any],
        message: str,
    ) -> dict[str, Any]:
        decision_log = {
            "error_type": error_type,
            "error_output": error_output[:200],
            "context_snapshot": self._decision_context_snapshot(context),
            "decision": {
                "selected_strategy": "",
                "priority": None,
                "reason": {},
                "alternatives_available": [],
                "decision_failure": f"{message}: {error_type}",
            },
            "execution": {"strategy_name": "", "steps": []},
            "verification": {"score": 0.0, "confidence": 0.0, "details": {}},
            "judgment": {
                "decision_correct": False,
                "alternative_would_succeed": "not_tested",
                "risk_assessment": "unknown",
            },
        }
        result = {
            "success": False,
            "error": f"{message}: {error_type}",
            "score": 0.0,
            "confidence": 0.0,
            "decision_log": decision_log,
        }
        self.execution_log.append(decision_log)
        return result

    def _run_primary_check(
        self,
        primary: Any,
        step_results: list[dict[str, Any]],
        context: dict[str, Any],
    ) -> dict[str, Any]:
        if primary == "path_assist_has_recommendation":
            data = self._latest_step_data(step_results)
            ok = bool(data.get("recommended_path")) and bool(data.get("safe_rerun_command"))
            return {
                "success": ok,
                "stdout": str(data),
                "stderr": "" if ok else "path assist has no recommendation",
                "returncode": 0 if ok else 1,
            }
        if primary == "manual_review_required":
            return {
                "success": False,
                "stdout": "",
                "stderr": "manual review required",
                "returncode": 1,
            }
        if context.get("dry_run"):
            return {
                "success": True,
                "stdout": f"dry_run: {self._display_command(primary)}",
                "stderr": "",
                "returncode": 0,
            }
        return self.run_command(primary, context)

    def _run_path_error_assist(self, context: dict[str, Any]) -> dict[str, Any]:
        command = list(context.get("command") or [])
        input_path = str(context.get("input_path") or self._extract_input_path(command)).strip()
        assist = build_path_error_assist(
            cwd=Path(context["cwd"]),
            input_path=input_path,
            command=command,
        )
        ok = bool(assist.get("recommended_path"))
        return {
            "success": ok,
            "stdout": str(assist),
            "stderr": "" if ok else "no candidate path found",
            "returncode": 0 if ok else 1,
            "data": assist,
        }

    def _git_status_porcelain(self, cwd: Path) -> str:
        result = self.run_command(["git", "status", "--porcelain"], {"cwd": str(cwd)}, timeout=10)
        return result["stdout"] if result["success"] else ""

    def _build_decision_log(
        self,
        *,
        error_type: str,
        error_output: str,
        strategies: list[dict[str, Any]],
        selected_strategy: dict[str, Any],
        context: dict[str, Any],
    ) -> dict[str, Any]:
        selected_name = selected_strategy.get("name", "")
        alternatives: list[dict[str, Any]] = []
        for strategy in strategies:
            strategy_name = strategy.get("name", "")
            if strategy_name == selected_name:
                continue
            precondition = strategy.get("precondition", {})
            precondition_met = self.evaluate_precondition(precondition, context)
            alternatives.append(
                {
                    "strategy": strategy_name,
                    "priority": strategy.get("priority"),
                    "precondition_met": precondition_met,
                    "reason_rejected": (
                        {} if precondition_met else self.get_rejection_reason(precondition, context)
                    ),
                }
            )
        return {
            "error_type": error_type,
            "error_output": error_output[:200],
            "context_snapshot": self._decision_context_snapshot(context),
            "decision": {
                "selected_strategy": selected_name,
                "priority": selected_strategy.get("priority"),
                "reason": selected_strategy.get("precondition", {}),
                "alternatives_available": alternatives,
            },
            "execution": {"strategy_name": "", "steps": []},
            "verification": {"score": 0.0, "confidence": 0.0, "details": {}},
            "judgment": {
                "decision_correct": False,
                "alternative_would_succeed": "not_tested",
                "risk_assessment": selected_strategy.get("risk", "unknown"),
            },
        }

    def _decision_context_snapshot(self, context: dict[str, Any]) -> dict[str, Any]:
        keys = [
            "cwd",
            "python_executable",
            "venv_exists",
            "venv_broken_likely",
            "requirements_exists",
            "has_input_path",
            "input_path",
            "dry_run",
            "python_version",
            "error_type",
        ]
        snapshot = {key: context.get(key) for key in keys if key in context}
        pip_list = context.get("pip_list", [])
        snapshot["pip_list_count"] = len(pip_list) if isinstance(pip_list, list) else 0
        return snapshot

    def _strategy_attempt_order(
        self,
        strategies: list[dict[str, Any]],
        selected_strategy: dict[str, Any],
    ) -> list[dict[str, Any]]:
        selected_name = selected_strategy.get("name", "")
        remaining = [
            strategy
            for strategy in sorted(strategies, key=lambda row: int(row.get("priority", 999)))
            if strategy.get("name", "") != selected_name
        ]
        return [selected_strategy, *remaining]

    def _resolve_python_executable(self, cwd: Path) -> str:
        for candidate in [
            cwd / ".venv" / "Scripts" / "python.exe",
            cwd / "venv" / "Scripts" / "python.exe",
            cwd / ".venv" / "bin" / "python",
            cwd / "venv" / "bin" / "python",
        ]:
            if candidate.exists():
                return str(candidate)
        return "python"

    def _extract_input_path(self, command: list[str]) -> str:
        for token in command:
            if not token or token.startswith("-"):
                continue
            if token in {"python", "python3", "py", "pytest", "-m"}:
                continue
            head = token.split("::", 1)[0]
            if head.endswith(".py") or "/" in head or "\\" in head:
                return head
        return ""

    def _latest_step_data(self, step_results: list[dict[str, Any]]) -> dict[str, Any]:
        for row in reversed(step_results):
            data = row.get("data")
            if isinstance(data, dict):
                return data
        return {}

    def _display_command(self, command: Any) -> str:
        if command is None:
            return ""
        if isinstance(command, str):
            return command
        if isinstance(command, list):
            return " ".join(str(part) for part in command)
        return str(command)
