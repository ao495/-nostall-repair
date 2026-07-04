from __future__ import annotations

from no_stall.repair.path_error import build_path_error_assist


def test_path_error_assist_recommends_similar_test_path(tmp_path):
    tests_dir = tmp_path / "tests"
    tests_dir.mkdir()
    (tests_dir / "test_demo_case.py").write_text(
        "def test_ok():\n    assert True\n",
        encoding="utf-8",
    )

    result = build_path_error_assist(
        cwd=tmp_path,
        input_path="tests/test_demo.py",
        command=["pytest", "tests/test_demo.py::test_ok"],
    )

    assert result["recommended_path"] == "tests\\test_demo_case.py"
    assert result["safe_rerun_command"] == "pytest tests\\test_demo_case.py::test_ok"


def test_path_error_assist_marks_invalid_syntax(tmp_path):
    result = build_path_error_assist(
        cwd=tmp_path,
        input_path='tests/"bad.py',
        command=["pytest", 'tests/"bad.py'],
    )

    assert result["path_error_reason"] == "invalid_path_syntax"
    assert result["recommended_path"] is None
