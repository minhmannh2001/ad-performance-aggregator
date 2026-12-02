from pathlib import Path

from aggregator import main

FIXTURES = Path(__file__).parent / "fixtures"


def test_writes_both_reports_matching_golden_files(tmp_path):
    exit_code = main(["--input", str(FIXTURES / "small.csv"), "--output", str(tmp_path)])

    assert exit_code == 0
    for name in ("top10_ctr.csv", "top10_cpa.csv"):
        expected = (FIXTURES / f"small_{name}").read_bytes()
        assert (tmp_path / name).read_bytes() == expected, name


def test_creates_missing_output_directory_and_overwrites_old_reports(tmp_path):
    output = tmp_path / "nested" / "results"
    output.mkdir(parents=True)
    (output / "top10_ctr.csv").write_text("stale")
    missing = tmp_path / "fresh" / "results"

    for directory in (output, missing):
        assert main(["--input", str(FIXTURES / "small.csv"), "--output", str(directory)]) == 0
        assert (directory / "top10_ctr.csv").read_bytes() == (FIXTURES / "small_top10_ctr.csv").read_bytes()
