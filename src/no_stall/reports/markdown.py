from __future__ import annotations

import json
from datetime import datetime
from typing import Any


def generate_markdown_report(result: dict[str, Any]) -> str:
    decision_log = result.get("decision_log", {})
    context = decision_log.get("context_snapshot", {}) if isinstance(decision_log, dict) else {}
    decision = decision_log.get("decision", {}) if isinstance(decision_log, dict) else {}
    judgment = decision_log.get("judgment", {}) if isinstance(decision_log, dict) else {}
    verification = decision_log.get("verification", {}) if isinstance(decision_log, dict) else {}
    details = verification.get("details", {}) if isinstance(verification, dict) else {}
    alternatives = decision.get("alternatives_available", [])
    result_label = "SUCCESS" if result.get("success") else "FAILED"

    lines = [
        "# NoStall Repair Log",
        f"**Date**: {datetime.now().isoformat(timespec='seconds')}",
        f"**Error Type**: {result.get('error_type', '')}",
        f"**Result**: {result_label}",
        f"**Duration**: {float(result.get('duration_sec', 0.0)):.3f}s",
        "",
        "## Error Detection",
        f"- **Pattern**: {decision_log.get('error_output') or result.get('error_type', '')}",
        "- **Context**:",
    ]
    for key in ["venv_exists", "venv_broken_likely", "requirements_exists", "python_executable"]:
        if key in context:
            lines.append(f"  - {key}: {context.get(key)}")
    if context.get("python_version"):
        lines.append(f"  - python_version: {str(context.get('python_version')).splitlines()[0]}")

    lines.extend(
        [
            "",
            "## Strategy Decision",
            f"- **Selected**: {decision.get('selected_strategy', '')} "
            f"(priority {decision.get('priority', '')})",
            f"- **Reason**: `{json.dumps(decision.get('reason', {}), ensure_ascii=False)}`",
            "- **Alternatives**:",
        ]
    )
    if isinstance(alternatives, list) and alternatives:
        for alternative in alternatives:
            if isinstance(alternative, dict):
                lines.append(
                    f"  - {alternative.get('strategy', '')}: "
                    f"precondition_met={alternative.get('precondition_met')} "
                    "reason="
                    f"`{json.dumps(alternative.get('reason_rejected', {}), ensure_ascii=False)}`"
                )
    else:
        lines.append("  - none")

    attempts = result.get("all_attempts") or [result]
    for attempt_index, attempt in enumerate(attempts, 1):
        lines.extend(
            [
                "",
                f"## Attempt {attempt_index}: {attempt.get('strategy_name', '')}",
                "### Steps",
            ]
        )
        for index, step in enumerate(attempt.get("steps", []), 1):
            status = "PASS" if step.get("success") else "FAILED"
            lines.extend(
                [
                    f"{index}. **{step.get('step_name', '')}**",
                    f"   - Command: `{step.get('cmd', '')}`",
                    f"   - Result: {status}",
                ]
            )
            if step.get("stderr"):
                lines.append(f"   - Error: `{str(step.get('stderr', '')).strip()[:300]}`")
        lines.extend(
            [
                "",
                "### Attempt Verification",
                f"- Score: {float(attempt.get('score', 0.0)):.2f} / 1.00",
                f"- Confidence: {float(attempt.get('confidence', 0.0)):.2f} / 1.00",
            ]
        )

    lines.extend(
        [
            "",
            "### Verification",
            f"- Primary Check: `{details.get('primary_check_cmd', '')}`",
            f"- Primary Result: {'PASS' if details.get('primary_check_success') else 'FAILED'}",
            f"- Score: {float(result.get('score', 0.0)):.2f} / 1.00",
            f"- Confidence: {float(result.get('confidence', 0.0)):.2f} / 1.00",
            "",
            "### Judgment",
            f"- Decision Correct: {bool(judgment.get('decision_correct'))}",
            "- Alternative Would Succeed: "
            f"{judgment.get('alternative_would_succeed', 'not_tested')}",
            f"- Risk Assessment: {judgment.get('risk_assessment', 'unknown')}",
            "",
            "## Summary",
            f"- Final Success: {bool(result.get('success'))}",
            f"- Total Attempts: {len(attempts)}",
            f"- Fallback Used: {bool(result.get('fallback_used'))}",
            f"- Total Duration: {float(result.get('duration_sec', 0.0)):.3f}s",
        ]
    )
    return "\n".join(lines) + "\n"
