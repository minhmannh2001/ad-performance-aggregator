import os
import re
import shutil
import subprocess
from pathlib import Path

import pytest

REPO_ROOT = Path(__file__).parent.parent
FIXTURES = Path(__file__).parent / "fixtures"
IMAGE = "ad-aggregator:test"

pytestmark = pytest.mark.docker


@pytest.fixture(scope="module")
def build_log():
    if shutil.which("docker") is None or subprocess.run(["docker", "info"], capture_output=True).returncode != 0:
        pytest.skip("Docker daemon not running")
    build = subprocess.run(
        ["docker", "build", "--progress=plain", "-t", IMAGE, str(REPO_ROOT)], capture_output=True, text=True
    )
    assert build.returncode == 0, build.stderr
    return build.stderr


def docker_run(data_dir, results_dir, *args):
    return subprocess.run(
        ["docker", "run", "--rm", "--user", f"{os.getuid()}:{os.getgid()}",
         "-v", f"{data_dir}:/data:ro", "-v", f"{results_dir}:/results", IMAGE, *args],
        capture_output=True,
        text=True,
    )


def test_image_writes_golden_reports_owned_by_the_host_user(build_log, tmp_path):
    data, results = tmp_path / "data", tmp_path / "results"
    data.mkdir()
    results.mkdir()
    shutil.copy(FIXTURES / "small.csv", data)

    run = docker_run(data, results, "--input", "/data/small.csv", "--output", "/results")

    assert run.returncode == 0, run.stderr
    for name in ("top10_ctr.csv", "top10_cpa.csv"):
        assert (results / name).read_bytes() == (FIXTURES / f"small_{name}").read_bytes(), name
        assert (results / name).stat().st_uid == os.getuid()


def test_image_has_no_dev_dependencies_so_polars_gives_the_install_hint(build_log, tmp_path):
    shutil.copy(FIXTURES / "small.csv", tmp_path)

    run = docker_run(tmp_path, tmp_path, "--input", "/data/small.csv", "--output", "/results", "--strategy", "polars")

    assert run.returncode == 1
    assert run.stderr.splitlines()[1:] == ["error: --strategy polars needs Polars: pip install -r requirements-dev.txt"]


def test_build_context_excludes_the_dataset_and_repo_extras(build_log):
    # .dockerignore keeps data/ (1GB), .git, tests, results, benchmarks out of the context sent to the daemon.
    # BuildKit transfers context incrementally, so its size line is unreliable: list what the context holds instead.
    probe = subprocess.run(
        ["docker", "build", "--no-cache", "--progress=plain", "-f", "-", str(REPO_ROOT)],
        input="FROM python:3.11-slim\nCOPY . /ctx\nRUN ls -A /ctx\n", capture_output=True, text=True,
    )
    assert probe.returncode == 0, probe.stderr
    listed = set(re.findall(r"^#\d+ [\d.]+ (\S+)$", probe.stderr, re.MULTILINE))
    assert "aggregator.py" in listed, probe.stderr
    assert not listed & {"data", ".git", "tests", "results", "benchmarks"}, listed


@pytest.mark.real_data
def test_image_reproduces_the_committed_results_on_the_real_dataset(build_log, tmp_path):
    data = REPO_ROOT / "data"
    if not (data / "ad_data.csv").exists():
        pytest.skip("data/ad_data.csv absent: run scripts/fetch_data.sh")

    run = docker_run(data, tmp_path, "--input", "/data/ad_data.csv", "--output", "/results")

    assert run.returncode == 0, run.stderr
    for name in ("top10_ctr.csv", "top10_cpa.csv"):
        assert (tmp_path / name).read_bytes() == (REPO_ROOT / "results" / name).read_bytes(), name
