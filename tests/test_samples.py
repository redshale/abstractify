"""End-to-end behavior preservation tests on real sample projects."""

from __future__ import annotations

import os
import subprocess
import sys
from pathlib import Path

import pytest

from abstractify.project import copy_project

SAMPLES_DIR = Path(__file__).parent / "samples"


def _run_pytest(project_dir: Path) -> subprocess.CompletedProcess[str]:
    env = os.environ.copy()
    env["PYTHONPATH"] = str(project_dir)
    return subprocess.run(
        [sys.executable, "-m", "pytest", "-q"],
        cwd=project_dir,
        env=env,
        capture_output=True,
        text=True,
        check=False,
    )


@pytest.mark.parametrize("sample_name", ["ledger", "inventory"])
@pytest.mark.parametrize("strip_comments", [False, True])
def test_sample_project_passes_before_and_after(
    sample_name: str, strip_comments: bool, tmp_path: Path
) -> None:
    sample_dir = SAMPLES_DIR / sample_name
    orig_res = _run_pytest(sample_dir)
    assert orig_res.returncode == 0, f"original {sample_name} failed:\n{orig_res.stdout}\n{orig_res.stderr}"

    abstract_dir = tmp_path / f"{sample_name}_abstract"
    mapping = copy_project([sample_dir], out_dir=abstract_dir, strip_comments=strip_comments)

    # Verify identifiers were actually renamed.
    assert len(mapping) >= 10
    py_texts = [p.read_text(encoding="utf-8") for p in abstract_dir.rglob("*.py")]
    assert any("x_" in text for text in py_texts)

    abs_res = _run_pytest(abstract_dir)
    assert abs_res.returncode == 0, f"abstracted {sample_name} failed:\n{abs_res.stdout}\n{abs_res.stderr}"
