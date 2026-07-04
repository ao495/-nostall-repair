from __future__ import annotations

from difflib import SequenceMatcher
from pathlib import Path
from typing import Any


def _safe_text(value: Any) -> str:
    return str(value).strip() if value is not None else ""


def _is_invalid_path_syntax(path_text: str) -> bool:
    if not path_text:
        return True
    return any(ch in path_text for ch in ['"', "<", ">", "|"])


def _relative_display(path: Path, cwd: Path) -> str:
    try:
        return str(path.resolve().relative_to(cwd.resolve()))
    except Exception:
        return str(path)


def _iter_candidate_roots(*, input_path: str, cwd: Path) -> list[Path]:
    roots: list[Path] = []
    parent_hint = Path(input_path).parent
    if str(parent_hint) and str(parent_hint) != ".":
        hinted = (cwd / parent_hint).resolve()
        if hinted.exists() and hinted.is_dir():
            roots.append(hinted)
    for common in ["tests", "test", "no_stall/tests"]:
        path = (cwd / common).resolve()
        if path.exists() and path.is_dir() and path not in roots:
            roots.append(path)
    if cwd.resolve() not in roots:
        roots.append(cwd.resolve())
    return roots


def _rank_candidates(*, input_path: str, cwd: Path, limit: int = 3) -> list[str]:
    suffix = Path(input_path).suffix.lower()
    pattern = f"*{suffix}" if suffix else "*"
    rows: list[tuple[float, str]] = []
    input_name = Path(input_path).name.lower()
    input_norm = input_path.replace("\\", "/").lower()
    scanned = 0
    max_scan = 3000
    seen_paths: set[str] = set()
    for root in _iter_candidate_roots(input_path=input_path, cwd=cwd):
        for candidate in root.rglob(pattern):
            if scanned >= max_scan:
                break
            scanned += 1
            if not candidate.is_file():
                continue
            rel = _relative_display(candidate, cwd).replace("\\", "/")
            rel_lower = rel.lower()
            if rel_lower in seen_paths:
                continue
            seen_paths.add(rel_lower)
            score = SequenceMatcher(None, input_norm, rel_lower).ratio()
            if input_name and Path(rel_lower).name == input_name:
                score += 0.25
            rows.append((score, rel))
        if len(rows) >= limit and root != cwd.resolve():
            break
    rows.sort(key=lambda item: (-item[0], item[1]))
    return [item[1].replace("/", "\\") for item in rows[: max(1, int(limit))]]


def _replace_path_token(command: list[str], old_token: str, new_token: str) -> list[str]:
    replaced: list[str] = []
    replaced_once = False
    old_nodeid_head = old_token.split("::", 1)[0]
    old_nodeid_tail = old_token[len(old_nodeid_head) :]
    for token in command:
        if not replaced_once and token == old_token:
            replaced.append(new_token)
            replaced_once = True
            continue
        if not replaced_once and token.startswith(old_nodeid_head) and old_nodeid_head:
            token_tail = token[len(old_nodeid_head) :]
            replaced.append(new_token + (token_tail or old_nodeid_tail))
            replaced_once = True
            continue
        replaced.append(token)
    return replaced


def build_path_error_assist(*, cwd: Path, input_path: str, command: list[str]) -> dict[str, Any]:
    input_path_text = _safe_text(input_path)
    reason = "target_not_found"
    if _is_invalid_path_syntax(input_path_text):
        reason = "invalid_path_syntax"

    candidate_paths = _rank_candidates(input_path=input_path_text, cwd=cwd, limit=3)
    if reason != "invalid_path_syntax" and candidate_paths:
        input_parent = _safe_text(str(Path(input_path_text).parent)).replace("/", "\\").strip("\\.")
        first_parent = (
            _safe_text(str(Path(candidate_paths[0]).parent))
            .replace("/", "\\")
            .strip("\\.")
        )
        if input_parent and first_parent and input_parent.lower() != first_parent.lower():
            reason = "cwd_mismatch"

    recommended_path = candidate_paths[0] if candidate_paths else None
    safe_rerun_command = None
    if recommended_path:
        patched_tokens = _replace_path_token(command, input_path_text, recommended_path)
        safe_rerun_command = " ".join(patched_tokens)

    return {
        "assist_available": True,
        "path_error_reason": reason,
        "cwd": str(cwd.resolve()),
        "input_path": input_path_text,
        "candidate_paths": candidate_paths,
        "recommended_path": recommended_path,
        "safe_rerun_command": safe_rerun_command,
    }
