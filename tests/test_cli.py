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


HEADER = "campaign_id,date,impressions,clicks,spend,conversions\n"
REPORT_HEADER = "campaign_id,total_impressions,total_clicks,total_spend,total_conversions,CTR,CPA\n"


def run_on(tmp_path, data_rows):
    """Run the CLI on a CSV built from data_rows; return (exit code, CTR report text, CPA report text)."""
    source = tmp_path / "input.csv"
    source.write_text(HEADER + "".join(row + "\n" for row in data_rows))
    output = tmp_path / "out"
    exit_code = main(["--input", str(source), "--output", str(output)])
    return exit_code, (output / "top10_ctr.csv").read_text(), (output / "top10_cpa.csv").read_text()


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
