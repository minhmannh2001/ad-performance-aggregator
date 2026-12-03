#!/usr/bin/env python3
"""Benchmark the aggregator CLI: wall time and peak memory summed over its whole process tree.

Usage: scripts/benchmark.py --input data/ad_data.csv --label parallel [--runs 3] -- "--workers 1" "--workers 4"
Each string after `--` is one case (extra CLI arguments); no case means the CLI defaults.
Writes benchmarks/<date>-<label>.md.
"""

import argparse
import datetime
import importlib.metadata
import os
import platform
import shlex
import statistics
import subprocess
import sys
import tempfile
import time
from pathlib import Path

import psutil

REPO_ROOT = Path(__file__).resolve().parent.parent
AGGREGATOR = REPO_ROOT / "aggregator.py"
SAMPLE_INTERVAL = 0.05
MB = 1024 * 1024


def _tree_rss(process: psutil.Process) -> int:
    total = 0
    for member in [process, *process.children(recursive=True)]:
        try:
            total += member.memory_info().rss
        except psutil.NoSuchProcess:
            pass
    return total


def measure(command: list[str]) -> tuple[float, int]:
    """Run command; return (wall seconds, peak RSS in bytes summed over the process and all its descendants).

    RSS is sampled every SAMPLE_INTERVAL seconds, so spikes shorter than that can be missed.
    Raises CalledProcessError if the command fails, so a broken run never produces numbers.
    """
    started = time.perf_counter()
    child = subprocess.Popen(command, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    process = psutil.Process(child.pid)
    peak = 0
    while child.poll() is None:
        try:
            peak = max(peak, _tree_rss(process))
        except psutil.NoSuchProcess:
            break
        time.sleep(SAMPLE_INTERVAL)
    if child.wait() != 0:
        raise subprocess.CalledProcessError(child.returncode, command)
    return time.perf_counter() - started, peak


def _command_output(command: list[str]) -> str:
    try:
        return subprocess.run(command, capture_output=True, text=True, check=True).stdout
    except (OSError, subprocess.CalledProcessError):
        return ""


def _cpu_model() -> str:
    model = _command_output(["sysctl", "-n", "machdep.cpu.brand_string"]).strip()
    if not model and Path("/proc/cpuinfo").exists():
        model = next((line.split(":", 1)[1].strip() for line in Path("/proc/cpuinfo").read_text().splitlines()
                      if line.startswith("model name")), "")
    return model or platform.processor() or "unknown"


def _disk_kind() -> str:
    for line in _command_output(["diskutil", "info", "/"]).splitlines():
        if line.strip().startswith("Solid State:"):
            return "SSD" if line.split(":", 1)[1].strip() == "Yes" else "HDD"
    return "unknown"


def _package_version(name: str) -> str:
    try:
        return importlib.metadata.version(name)
    except importlib.metadata.PackageNotFoundError:
        return "not installed"


def _commit() -> str:
    """Short hash of the benchmarked code, suffixed -dirty when the working tree has uncommitted changes."""
    git = ["git", "-C", str(REPO_ROOT)]
    sha = _command_output([*git, "rev-parse", "--short", "HEAD"]).strip() or "unknown"
    return f"{sha}-dirty" if _command_output([*git, "status", "--porcelain"]).strip() else sha


def _machine_info(input_path: Path) -> list[tuple[str, str]]:
    return [
        ("Commit", _commit()),
        ("CPU", _cpu_model()),
        ("Cores", str(os.cpu_count())),
        ("RAM", f"{psutil.virtual_memory().total / 1024**3:.0f} GB"),
        ("OS", platform.platform()),
        ("Python", platform.python_version()),
        ("Polars", _package_version("polars")),
        ("Disk", _disk_kind()),
        ("Input", f"{input_path} ({input_path.stat().st_size / 1e6:,.0f} MB)"),
        # Background load skews multi-process timings most: record how busy the machine was when measuring began.
        ("Load before", " / ".join(f"{load:.2f}" for load in os.getloadavg()) + " (1 / 5 / 15 min)"),
        ("Swap before", f"{psutil.swap_memory().used / MB:,.0f} MB used"),
    ]


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--input", required=True, type=Path, help="CSV file passed to the CLI")
    parser.add_argument("--label", required=True, help="stage name, used in the log file name")
    parser.add_argument("--runs", type=int, default=3, help="measured runs per case (after 1 warm-up)")
    parser.add_argument("--log-dir", type=Path, default=REPO_ROOT / "benchmarks", help="where to write the log")
    parser.add_argument("cases", nargs="*", help="extra CLI arguments per case, after `--`")
    args = parser.parse_args(argv)

    machine = "\n".join(f"| {name} | {value} |" for name, value in _machine_info(args.input))
    rows = []
    with tempfile.TemporaryDirectory() as output:
        for case in args.cases or [""]:
            command = [sys.executable, str(AGGREGATOR), "--input", str(args.input), "--output", output,
                       *shlex.split(case)]
            try:
                measure(command)  # warm-up: loads the file into the OS page cache
                samples = [measure(command) for _ in range(args.runs)]
            except subprocess.CalledProcessError as error:
                print(f"error: case {case!r} failed with exit code {error.returncode}", file=sys.stderr)
                return 1
            times = sorted(seconds for seconds, _ in samples)
            peak = statistics.median(rss for _, rss in samples)
            rows.append(f"| `{case or '(default)'}` | {statistics.median(times):.2f} s "
                        f"| {times[0]:.2f}–{times[-1]:.2f} s | {peak / MB:,.0f} MB |")

    today = f"{datetime.date.today():%Y-%m-%d}"
    log = f"""# Benchmark: {args.label}

Date: {today}. Each case runs `python aggregator.py --input <input> --output <tmp dir> <case>`.

## Machine

| Item | Value |
|---|---|
{machine}

## Results

{args.runs} measured runs per case, after 1 warm-up run.

| Case | Median time | Min–max | Peak RSS (median) |
|---|---|---|---|
{chr(10).join(rows)}

## Method and limits

- Wall time covers the whole CLI process, including Python start-up.
- Peak RSS is the largest sample of RSS summed over the CLI process and all its descendants, sampled every
  {SAMPLE_INTERVAL * 1000:.0f} ms. Spikes shorter than that can be missed, and summing double-counts pages shared
  between processes (e.g. the interpreter), so multi-process figures are an upper bound.
- Warm OS page cache only (the warm-up run reads the file first). Cold-cache runs would need `sudo purge`
  and are not reported.
"""
    args.log_dir.mkdir(parents=True, exist_ok=True)
    log_path = args.log_dir / f"{today}-{args.label}.md"
    log_path.write_text(log)
    print(f"wrote {log_path}", file=sys.stderr)
    return 0


if __name__ == "__main__":
    sys.exit(main())
