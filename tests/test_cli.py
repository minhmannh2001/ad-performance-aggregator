import os
import re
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


def test_without_output_reports_go_to_results_in_the_repo_root(tmp_path, monkeypatch, capsys):
    import aggregator

    assert aggregator.DEFAULT_OUTPUT == REPO_ROOT / "results"
    monkeypatch.setattr(aggregator, "DEFAULT_OUTPUT", tmp_path / "results")  # keep the committed results/ intact

    assert main(["--input", str(FIXTURES / "small.csv")]) == 0
    assert_matches_golden(tmp_path / "results")
    assert capsys.readouterr().err.splitlines()[-1].startswith(f"wrote {tmp_path / 'results' / 'top10_ctr.csv'}")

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
    assert result.stderr.splitlines()[1:] == ["error: missing required column: spend"]


def test_missing_input_file_fails_with_one_line(tmp_path, capsys):
    missing = tmp_path / "nope.csv"

    assert main(["--input", str(missing), "--output", str(tmp_path)]) == 1
    assert capsys.readouterr().err.splitlines()[1:] == [f"error: No such file or directory: {missing}"]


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


def test_missing_input_argument_exits_with_code_2():
    with pytest.raises(SystemExit) as exit_info:
        main(["--output", "only-output"])

    assert exit_info.value.code == 2


def test_row_with_wrong_field_count_is_skipped(tmp_path):
    exit_code, ctr_report, _ = run_on(tmp_path, [
        "CMP001,2025-01-01,1000,50,10.00",
        "CMP002,2025-01-01,1000,30,12.00,4",
    ])

    assert exit_code == 0
    assert ctr_report == REPORT_HEADER + "CMP002,1000,30,12.00,4,0.0300,3.00\n"


@pytest.mark.parametrize(
    "bad_row",
    [
        "",
        ",2025-01-01,1000,50,10.00,5",
        "CMP001,2025-01-01,abc,50,10.00,5",
        "CMP001,2025-01-01,1000,-3,10.00,5",
        "CMP001,2025-01-01,1000,50,10.00,",
        "CMP001,2025-01-01,1000,50,10.005,5",
        "CMP001,2025-01-01,1000,50,-0.50,5",
        "CMP001,2025-01-01,1000,50,10.,5",
        "CMP001,2025-01-01,1000,50,ten,5",
    ],
    ids=[
        "blank-line",
        "empty-campaign-id",
        "non-numeric-impressions",
        "negative-clicks",
        "empty-conversions",
        "spend-3-decimals",
        "negative-spend",
        "spend-trailing-dot",
        "non-numeric-spend",
    ],
)
def test_malformed_row_is_skipped(tmp_path, bad_row):
    exit_code, ctr_report, cpa_report = run_on(tmp_path, [bad_row, "CMP002,2025-01-01,1000,30,12.00,4"])

    assert exit_code == 0
    assert ctr_report == cpa_report == REPORT_HEADER + "CMP002,1000,30,12.00,4,0.0300,3.00\n"


ROWS_WITH_SEVEN_BAD = [
    "CMP002,2025-01-01,1000,30,12.00,4",  # line 2
    "CMP001,x",  # line 3
    "CMP002,2025-01-02,1000,30,12.00,4",  # line 4
    "CMP001,2025-01-01,abc,50,10.00,5",  # line 5
    "CMP001,2025-01-01,1000,-3,10.00,5",  # line 6
    "CMP001,2025-01-01,1000,50,1.234,5",  # line 7
    ",2025-01-01,1000,50,10.00,5",  # line 8
    "",  # line 9
    "CMP001,2025-01-01,1000,50,10.00,z",  # line 10
]


@pytest.mark.parametrize(
    ("prefix", "newline"),
    [(b"", b"\n"), (b"", b"\r\n"), (b"\xef\xbb\xbf", b"\n")],
    ids=["lf", "crlf", "bom"],
)
def test_skipped_rows_are_reported_with_line_numbers(tmp_path, capsys, prefix, newline):
    source = tmp_path / "input.csv"
    lines = [HEADER.strip(), *ROWS_WITH_SEVEN_BAD]
    source.write_bytes(prefix + b"".join(line.encode() + newline for line in lines))

    assert main(["--input", str(source), "--output", str(tmp_path)]) == 0
    reported = [line for line in capsys.readouterr().err.splitlines() if line.startswith(("skipped", "..."))]
    assert reported == [
        "skipped line 3: expected 6 fields, got 2",
        "skipped line 5: invalid impressions: 'abc'",
        "skipped line 6: negative clicks: '-3'",
        "skipped line 7: invalid spend: '1.234'",
        "skipped line 8: empty campaign_id",
        "... and 2 more skipped rows",
    ]


def test_date_and_business_rules_are_not_validated(tmp_path, capsys):
    exit_code, ctr_report, _ = run_on(tmp_path, [
        "CMP001,not-a-date,1000,50,10.00,5",
        "CMP002,2025-01-01,100,150,12.00,200",  # clicks > impressions, conversions > clicks
    ])

    assert exit_code == 0
    assert ctr_report == REPORT_HEADER + (
        "CMP002,100,150,12.00,200,1.5000,0.06\n"
        "CMP001,1000,50,10.00,5,0.0500,2.00\n"
    )
    assert "processed 2 rows, skipped 0," in capsys.readouterr().err


def test_strict_mode_fails_on_first_malformed_row(tmp_path, capsys):
    source = tmp_path / "input.csv"
    source.write_text(HEADER + "".join(row + "\n" for row in ROWS_WITH_SEVEN_BAD))
    output = tmp_path / "out"

    assert main(["--input", str(source), "--output", str(output), "--strict"]) == 1
    assert capsys.readouterr().err.splitlines()[1:] == ["error: line 3: expected 6 fields, got 2"]
    assert not output.exists()


def test_summary_goes_to_stderr_and_stdout_stays_empty(tmp_path, capsys):
    source = tmp_path / "input.csv"
    source.write_text(HEADER + "".join(row + "\n" for row in ROWS_WITH_SEVEN_BAD))
    output = tmp_path / "out"

    assert main(["--input", str(source), "--output", str(output)]) == 0
    captured = capsys.readouterr()
    assert captured.out == ""
    summary = captured.err.splitlines()[-2:]
    assert re.fullmatch(rf"processed 9 rows, skipped 7, in \d+\.\d\ds \(parallel, {os.cpu_count()} workers\)", summary[0])
    assert summary[1] == f"wrote {output / 'top10_ctr.csv'}, {output / 'top10_cpa.csv'}"


@pytest.mark.parametrize(
    ("options", "description"),
    [(["--strategy", "streaming"], "streaming"), (["--strategy", "parallel", "--workers", "3"], "parallel, 3 workers")],
)
def test_strategy_can_be_chosen(tmp_path, capsys, options, description):
    assert main(["--input", str(FIXTURES / "small.csv"), "--output", str(tmp_path), *options]) == 0
    assert_matches_golden(tmp_path)
    assert capsys.readouterr().err.splitlines()[-2].endswith(f"({description})")


@pytest.mark.parametrize("options", [["--workers", "0"], ["--strategy", "nope"]])
def test_invalid_strategy_options_exit_with_code_2(tmp_path, options):
    with pytest.raises(SystemExit) as exit_info:
        main(["--input", str(FIXTURES / "small.csv"), "--output", str(tmp_path), *options])

    assert exit_info.value.code == 2


def test_polars_strategy_without_polars_installed_gives_install_hint(tmp_path, capsys, monkeypatch):
    monkeypatch.setitem(sys.modules, "polars", None)  # makes `import polars` fail

    assert main(["--input", str(FIXTURES / "small.csv"), "--output", str(tmp_path), "--strategy", "polars"]) == 1
    assert capsys.readouterr().err.splitlines()[1:] == [
        "error: --strategy polars needs Polars: pip install -r requirements-dev.txt"
    ]


def test_without_progress_one_line_says_it_is_running_and_how_to_see_progress(tmp_path, capsys):
    assert main(["--input", str(FIXTURES / "small.csv"), "--output", str(tmp_path)]) == 0

    first = capsys.readouterr().err.splitlines()[0]
    assert first.startswith(f"aggregating {FIXTURES / 'small.csv'} (parallel, {os.cpu_count()} workers)")
    assert "--progress" in first


@pytest.mark.parametrize("strategy", ["streaming", "parallel"])
def test_progress_option_shows_progress_up_to_100_percent(tmp_path, capsys, strategy):
    assert main(["--input", str(FIXTURES / "small.csv"), "--output", str(tmp_path), "--strategy", strategy,
                 "--progress"]) == 0

    err = capsys.readouterr().err
    assert "progress is off" not in err
    last_update = err.split("\n")[1].split("\r")[-1]  # updates redraw one line with \r
    assert last_update.startswith("progress: 100%")
    assert err.splitlines()[-2].startswith("processed 15 rows")


def test_progress_option_with_polars_says_progress_is_unavailable(tmp_path, capsys):
    pytest.importorskip("polars")
    assert main(["--input", str(FIXTURES / "small.csv"), "--output", str(tmp_path), "--strategy", "polars",
                 "--progress"]) == 0

    assert "progress is not available for --strategy polars" in capsys.readouterr().err.splitlines()[0]
