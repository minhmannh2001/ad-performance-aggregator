import subprocess
import sys
from pathlib import Path

import pytest

from aggregator import main

FIXTURES = Path(__file__).parent / "fixtures"
REPO_ROOT = Path(__file__).parent.parent
HEADER = "campaign_id,date,impressions,clicks,spend,conversions\n"
REPORT_HEADER = "campaign_id,total_impressions,total_clicks,total_spend,total_conversions,CTR,CPA\n"


def assert_matches_golden(output):
    for name in ("top10_ctr.csv", "top10_cpa.csv"):
        assert (output / name).read_bytes() == (FIXTURES / f"small_{name}").read_bytes(), name


def run_on(tmp_path, data_rows):
    """Run the CLI on a CSV built from data_rows; return (exit code, CTR report text, CPA report text)."""
    source = tmp_path / "input.csv"
    source.write_text(HEADER + "".join(row + "\n" for row in data_rows))
    output = tmp_path / "out"
    exit_code = main(["--input", str(source), "--output", str(output)])
    return exit_code, (output / "top10_ctr.csv").read_text(), (output / "top10_cpa.csv").read_text()


def test_writes_both_reports_matching_golden_files(tmp_path):
    assert main(["--input", str(FIXTURES / "small.csv"), "--output", str(tmp_path)]) == 0
    assert_matches_golden(tmp_path)


def test_creates_missing_output_directory_and_overwrites_old_reports(tmp_path):
    output = tmp_path / "nested" / "results"
    output.mkdir(parents=True)
    (output / "top10_ctr.csv").write_text("stale")
    missing = tmp_path / "fresh" / "results"

    for directory in (output, missing):
        assert main(["--input", str(FIXTURES / "small.csv"), "--output", str(directory)]) == 0
        assert_matches_golden(directory)


def test_campaign_without_conversions_has_empty_cpa_and_is_left_out_of_cpa_report(tmp_path):
    exit_code, ctr_report, cpa_report = run_on(tmp_path, [
        "CMP001,2025-01-01,1000,50,10.00,0",
        "CMP002,2025-01-01,1000,20,8.00,0",
        "CMP002,2025-01-02,1000,20,8.00,4",
    ])

    assert exit_code == 0
    assert ctr_report == REPORT_HEADER + (
        "CMP001,1000,50,10.00,0,0.0500,\n"
        "CMP002,2000,40,16.00,4,0.0200,4.00\n"
    )
    assert cpa_report == REPORT_HEADER + "CMP002,2000,40,16.00,4,0.0200,4.00\n"


def test_campaign_without_impressions_has_empty_ctr_and_is_left_out_of_ctr_report(tmp_path):
    exit_code, ctr_report, cpa_report = run_on(tmp_path, [
        "CMP001,2025-01-01,0,0,10.00,5",
        "CMP002,2025-01-01,1000,30,12.00,4",
    ])

    assert exit_code == 0
    assert ctr_report == REPORT_HEADER + "CMP002,1000,30,12.00,4,0.0300,3.00\n"
    assert cpa_report == REPORT_HEADER + (
        "CMP001,0,0,10.00,5,,2.00\n"
        "CMP002,1000,30,12.00,4,0.0300,3.00\n"
    )


def test_campaign_without_impressions_or_conversions_appears_in_neither_report(tmp_path):
    exit_code, ctr_report, cpa_report = run_on(tmp_path, [
        "CMP001,2025-01-01,0,0,0.00,0",
        "CMP002,2025-01-01,1000,30,12.00,4",
    ])

    assert exit_code == 0
    assert ctr_report == cpa_report == REPORT_HEADER + "CMP002,1000,30,12.00,4,0.0300,3.00\n"


def test_columns_are_matched_by_name_not_position(tmp_path):
    lines = (FIXTURES / "small.csv").read_text().splitlines()
    reordered = tmp_path / "reordered.csv"
    reordered.write_text("".join(",".join(reversed(line.split(","))) + "\n" for line in lines))

    assert main(["--input", str(reordered), "--output", str(tmp_path)]) == 0
    assert_matches_golden(tmp_path)


def test_missing_required_column_fails_with_one_line_and_no_traceback(tmp_path):
    source = tmp_path / "no_spend.csv"
    source.write_text("campaign_id,date,impressions,clicks,conversions\nCMP001,2025-01-01,100,5,1\n")

    result = subprocess.run(
        [sys.executable, str(REPO_ROOT / "aggregator.py"), "--input", str(source), "--output", str(tmp_path)],
        capture_output=True,
        text=True,
    )

    assert result.returncode == 1
    assert result.stderr.splitlines() == ["error: missing required column: spend"]


def test_missing_input_file_fails_with_one_line(tmp_path, capsys):
    missing = tmp_path / "nope.csv"

    assert main(["--input", str(missing), "--output", str(tmp_path)]) == 1
    assert capsys.readouterr().err.splitlines() == [f"error: No such file or directory: {missing}"]


def test_utf8_bom_is_ignored(tmp_path):
    with_bom = tmp_path / "bom.csv"
    with_bom.write_bytes(b"\xef\xbb\xbf" + (FIXTURES / "small.csv").read_bytes())

    assert main(["--input", str(with_bom), "--output", str(tmp_path)]) == 0
    assert_matches_golden(tmp_path)


def test_crlf_line_endings_give_the_same_reports(tmp_path):
    crlf = tmp_path / "crlf.csv"
    crlf.write_bytes((FIXTURES / "small.csv").read_bytes().replace(b"\n", b"\r\n"))

    assert main(["--input", str(crlf), "--output", str(tmp_path)]) == 0
    assert_matches_golden(tmp_path)


@pytest.mark.parametrize("content", ["", HEADER], ids=["empty", "header-only"])
def test_input_without_data_rows_gives_header_only_reports(tmp_path, content):
    source = tmp_path / "input.csv"
    source.write_text(content)

    assert main(["--input", str(source), "--output", str(tmp_path)]) == 0
    for name in ("top10_ctr.csv", "top10_cpa.csv"):
        assert (tmp_path / name).read_text() == REPORT_HEADER


def test_missing_arguments_exit_with_code_2():
    with pytest.raises(SystemExit) as exit_info:
        main(["--input", "only-input.csv"])

    assert exit_info.value.code == 2
