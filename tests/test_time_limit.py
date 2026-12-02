"""Tests for SOLVER_MAX_TIME_S, the optional solve time limit of solver.py.

Unset, the limit is 60 seconds. A positive number replaces it. Any other
value stops the solve with a message before the solver starts.

    python3 scripts/py --dev -m pytest tests/test_time_limit.py
    python3 scripts/py tests/test_time_limit.py   (stdlib only)
"""

from __future__ import annotations

import json
import os
import subprocess
import sys
import tempfile
from pathlib import Path

REPO = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(REPO))

import solver  # noqa: E402


def run_sample(limit: str | None, out_dir: Path) -> subprocess.CompletedProcess:
    """Solve the sample into out_dir, with SOLVER_MAX_TIME_S set to limit."""
    config = json.loads((REPO / "config" / "sample_rules.json").read_text())
    config["input_dir"] = str(REPO / config["input_dir"])
    config["output_csv"] = str(out_dir / "schedule.csv")
    cfg_dir = out_dir / "config"
    cfg_dir.mkdir()
    cfg = cfg_dir / "rules.json"
    cfg.write_text(json.dumps(config))
    env = dict(os.environ)
    env.pop("SOLVER_MAX_TIME_S", None)
    if limit is not None:
        env["SOLVER_MAX_TIME_S"] = limit
    return subprocess.run(
        [sys.executable, "solver.py", "--config", str(cfg)],
        cwd=REPO, env=env, capture_output=True, text=True,
    )


def with_env(value: str | None) -> float:
    old = os.environ.pop("SOLVER_MAX_TIME_S", None)
    try:
        if value is not None:
            os.environ["SOLVER_MAX_TIME_S"] = value
        return solver.max_time_seconds()
    finally:
        os.environ.pop("SOLVER_MAX_TIME_S", None)
        if old is not None:
            os.environ["SOLVER_MAX_TIME_S"] = old


def test_unset_keeps_60_seconds():
    assert with_env(None) == 60


def test_a_positive_number_sets_the_limit():
    assert with_env("15") == 15
    assert with_env("2.5") == 2.5


def test_a_bad_value_stops_with_a_message():
    for bad in ("0", "-5", "abc", "", "nan", "inf"):
        try:
            with_env(bad)
        except SystemExit as exc:
            assert "SOLVER_MAX_TIME_S must be a positive number" in str(exc), bad
        else:
            raise AssertionError(f"SOLVER_MAX_TIME_S={bad!r} was accepted")


def test_a_bad_value_stops_the_solve_before_it_starts():
    with tempfile.TemporaryDirectory() as tmp:
        result = run_sample("ten", Path(tmp))
        assert result.returncode != 0, result.stdout
        assert "SOLVER_MAX_TIME_S must be a positive number" in result.stderr, result.stderr
        assert "Status:" not in result.stdout
        assert not (Path(tmp) / "schedule.csv").exists()


def test_a_short_limit_still_writes_a_schedule():
    with tempfile.TemporaryDirectory() as tmp:
        result = run_sample("20", Path(tmp))
        assert result.returncode == 0, result.stdout + result.stderr
        assert "Status: OPTIMAL" in result.stdout or "Status: FEASIBLE" in result.stdout, result.stdout
        assert (Path(tmp) / "schedule.csv").stat().st_size > 0


if __name__ == "__main__":
    for name, fn in sorted(globals().items()):
        if name.startswith("test_") and callable(fn):
            fn()
            print(f"ok - {name}")
