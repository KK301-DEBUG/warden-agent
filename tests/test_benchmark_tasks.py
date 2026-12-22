"""Every benchmark task must be solvable and must not pass by accident. No LLM, no Docker."""
import json
import os
import shutil
import subprocess
import sys
from pathlib import Path

import pytest

TASKS = sorted(p.parent for p in Path("evals/tasks").glob("*/task.json"))


def run_tests(repo: Path, target: str) -> int:
    env = {**os.environ, "PYTHONPATH": str(repo), "PYTHONDONTWRITEBYTECODE": "1"}
    return subprocess.run([sys.executable, "-m", "pytest", "-q", "-p", "no:cacheprovider", target],
                          cwd=repo, env=env, capture_output=True, timeout=60).returncode


@pytest.mark.parametrize("task", TASKS, ids=lambda p: p.name)
def test_task_is_valid(task, tmp_path):
    spec = json.loads((task / "task.json").read_text(encoding="utf-8"))
    assert spec["difficulty"] in ("easy", "medium", "hard")

    repo = tmp_path / "repo"
    shutil.copytree(task / "repo", repo)
    shutil.copytree(task / "hidden_tests", repo / "_hidden_tests")
    assert run_tests(repo, "_hidden_tests") == 1, "hidden tests must fail on the original code"

    shutil.copytree(task / "solution", repo, dirs_exist_ok=True)
    assert run_tests(repo, "_hidden_tests") == 0, "hidden tests must pass on the reference solution"
    if (repo / "tests").exists():
        assert run_tests(repo, "tests") == 0, "visible tests must pass on the reference solution"
