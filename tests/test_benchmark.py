import datetime
import sys
from pathlib import Path

import pytest

pytest.importorskip("psutil")

from benchmark import main, measure  # noqa: E402

FIXTURE = Path(__file__).parent / "fixtures" / "small.csv"

MB = 1024 * 1024


def test_measure_counts_memory_of_child_processes_and_wall_time():
    child = "import time; data = b'x' * (150 * 1024 * 1024); time.sleep(0.5)"
    parent = f"import subprocess, sys; subprocess.run([sys.executable, '-c', {child!r}], check=True)"

    seconds, peak_rss = measure([sys.executable, "-c", parent])

    assert seconds >= 0.5
    assert peak_rss >= 150 * MB


def test_writes_markdown_log_with_machine_info_and_one_row_per_case(tmp_path):
    exit_code = main([
        "--input", str(FIXTURE), "--label", "demo", "--runs", "1", "--log-dir", str(tmp_path),
        "--", "", "--strict",
    ])

    assert exit_code == 0
    log = (tmp_path / f"{datetime.date.today():%Y-%m-%d}-demo.md").read_text()
    for field in ("Commit", "CPU", "Cores", "RAM", "OS", "Python", "Polars", "Disk", "Input", "Load before", "Swap before"):
        assert f"| {field} |" in log
    rows = [line for line in log.splitlines() if line.startswith("| `")]
    assert [row.split(" | ")[0] for row in rows] == ["| `(default)`", "| `--strict`"]


def test_failing_cli_run_aborts_without_writing_a_log(tmp_path, capsys):
    exit_code = main([
        "--input", str(FIXTURE), "--label", "broken", "--runs", "1", "--log-dir", str(tmp_path),
        "--", "--no-such-flag",
    ])

    assert exit_code == 1
    assert list(tmp_path.iterdir()) == []
    assert "exit code 2" in capsys.readouterr().err
