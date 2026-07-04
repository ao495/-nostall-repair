from __future__ import annotations

from typing import Any


REPAIR_TEMPLATES: dict[str, dict[str, Any]] = {
    "missing_pytest": {
        "category": "environment_dependency_missing",
        "detection": {
            "error_patterns": [
                r"ModuleNotFoundError.*pytest",
                r"No module named ['\"]pytest['\"]",
                r"No module named pytest",
            ],
        },
        "strategies": [
            {
                "name": "direct_install_strategy",
                "priority": 1,
                "precondition": {
                    "venv_broken_likely": False,
                },
                "hypothesis": "pytest is missing from the active Python environment.",
                "expected_effect": "Install pytest with the shortest repair path.",
                "risk": "time (30sec), data loss (none)",
                "steps": [
                    {
                        "name": "direct_pytest_install",
                        "cmd": ["python", "-m", "pip", "install", "pytest"],
                        "expect": "success",
                    }
                ],
                "verify": {
                    "primary": ["python", "-m", "pytest", "--version"],
                    "secondary": [["python", "-m", "pip", "show", "pytest"]],
                    "blast_check": "git_status_unchanged",
                },
            },
            {
                "name": "requirements_install_strategy",
                "priority": 2,
                "precondition": {
                    "requirements_exists": True,
                    "venv_broken_likely": False,
                },
                "hypothesis": "The project dependency set has not been installed.",
                "expected_effect": "Install project dependencies from requirements.txt.",
                "risk": "time (1-5min), data loss (none)",
                "steps": [
                    {
                        "name": "upgrade_pip",
                        "cmd": ["python", "-m", "pip", "install", "--upgrade", "pip"],
                        "expect": "success",
                    },
                    {
                        "name": "install_requirements",
                        "cmd": ["python", "-m", "pip", "install", "-r", "requirements.txt"],
                        "expect": "success",
                    },
                ],
                "verify": {
                    "primary": ["python", "-m", "pytest", "--version"],
                    "secondary": [["python", "-m", "pip", "show", "pytest"]],
                    "blast_check": "git_status_unchanged",
                },
            },
            {
                "name": "env_rebuild_strategy",
                "priority": 3,
                "precondition": {
                    "venv_exists": True,
                    "venv_broken_likely": True,
                    "requirements_exists": True,
                },
                "hypothesis": "The local virtual environment is incomplete or broken.",
                "expected_effect": "Recreate a usable dependency environment.",
                "risk": "time (5-10min), data loss (none)",
                "steps": [
                    {
                        "name": "ensure_pip",
                        "cmd": ["python", "-m", "ensurepip", "--upgrade"],
                        "expect": "success",
                    },
                    {
                        "name": "install_requirements",
                        "cmd": ["python", "-m", "pip", "install", "-r", "requirements.txt"],
                        "expect": "success",
                    },
                ],
                "verify": {
                    "primary": ["python", "-m", "pytest", "--version"],
                    "secondary": [["python", "-m", "pip", "show", "pytest"]],
                    "blast_check": "git_status_unchanged",
                },
            },
        ],
    },
    "path_error": {
        "category": "target_path_not_found",
        "detection": {
            "error_patterns": [
                r"file or directory not found",
                r"ERROR: file or directory not found",
                r"path not found",
            ],
        },
        "strategies": [
            {
                "name": "find_similar_tests_strategy",
                "priority": 1,
                "precondition": {"has_input_path": True},
                "hypothesis": "The requested test path is misspelled or moved.",
                "expected_effect": "Find nearby test files and build a safe rerun command.",
                "risk": "data loss (none)",
                "steps": [
                    {
                        "name": "path_error_assist",
                        "action": "path_error_assist",
                        "expect": "success",
                    }
                ],
                "verify": {
                    "primary": "path_assist_has_recommendation",
                    "secondary": [],
                    "blast_check": "minimal",
                },
            }
        ],
    },
    "permission_denied": {
        "category": "locked_or_inaccessible_temp_path",
        "detection": {"error_patterns": [r"Permission denied", r"Access is denied"]},
        "strategies": [
            {
                "name": "exclude_inaccessible_temp_dirs_strategy",
                "priority": 1,
                "precondition": {},
                "hypothesis": "A generated temp directory is locked or inaccessible.",
                "expected_effect": "Avoid scanning known temp paths that stop discovery.",
                "risk": "may skip stale generated artifacts",
                "steps": [],
                "verify": {
                    "primary": "manual_review_required",
                    "secondary": [],
                    "blast_check": "minimal",
                },
            }
        ],
    },
    "syntax_error": {
        "category": "source_or_config_parse_failure",
        "detection": {"error_patterns": [r"SyntaxError", r"JSONDecodeError", r"YAMLError"]},
        "strategies": [
            {
                "name": "parse_target_file_strategy",
                "priority": 1,
                "precondition": {"has_input_path": True},
                "hypothesis": "A Python, JSON, or YAML file cannot be parsed.",
                "expected_effect": "Identify the failing file and line before editing.",
                "risk": "data loss (none)",
                "steps": [],
                "verify": {
                    "primary": "manual_review_required",
                    "secondary": [],
                    "blast_check": "minimal",
                },
            }
        ],
    },
    "assertion_error": {
        "category": "test_assertion_or_contract_mismatch",
        "detection": {"error_patterns": [r"AssertionError", r"FAILED .*::"]},
        "strategies": [
            {
                "name": "failing_test_focus_strategy",
                "priority": 1,
                "precondition": {},
                "hypothesis": "The implementation and test contract disagree.",
                "expected_effect": "Extract the narrow failing test for a fix plan.",
                "risk": "requires code review before mutation",
                "steps": [],
                "verify": {
                    "primary": "manual_review_required",
                    "secondary": [],
                    "blast_check": "minimal",
                },
            }
        ],
    },
}


def get_repair_template(error_type: str) -> dict[str, Any] | None:
    return REPAIR_TEMPLATES.get(error_type)
