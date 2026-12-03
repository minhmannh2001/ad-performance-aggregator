from pathlib import Path

import pytest

pytest.importorskip("polars")

from ad_aggregator.core import InputError, MalformedRowError  # noqa: E402
from ad_aggregator.strategies import polars, streaming  # noqa: E402
from test_strategies import AGREED, MALFORMED  # noqa: E402

FIXTURES = Path(__file__).parent / "fixtures"


def comparable(result):
    """What Polars must agree on with stdlib: everything except the wording of skip reasons."""
    return result.totals, result.rows, result.skipped, [line for line, _ in result.skip_examples]


def test_polars_matches_streaming_on_golden_fixture():
    source = FIXTURES / "small.csv"

    assert comparable(polars(source, strict=False, workers=1)) == comparable(streaming(source, strict=False))


@pytest.mark.parametrize("fixture", AGREED)
def test_polars_matches_streaming_on_agreed_fixtures(tmp_path, fixture):
    source = tmp_path / "input.csv"
    source.write_bytes(AGREED[fixture])

    assert comparable(polars(source, strict=False, workers=1)) == comparable(streaming(source, strict=False))


BASE_ROW = {"campaign_id": "CMP001", "date": "2025-01-01", "impressions": "100", "clicks": "5", "spend": "1.00",
            "conversions": "1"}


@pytest.mark.parametrize(
    ("column", "value", "stdlib_accepts", "polars_accepts"),
    [
        # Syntax leniency: each side keeps its native parser (reviewed in issue #9).
        ("impressions", " 12", True, False),
        ("impressions", "12 ", True, False),
        ("impressions", "1_000", True, False),
        ("impressions", "١٢", True, False),  # Arabic-Indic digits
        ("impressions", "１２", True, False),  # full-width digits
        ("spend", " 5.50", True, False),
        ("spend", "5.50 ", True, False),
        ("spend", "1_000.00", True, False),
        ("spend", "１.５", True, False),
        ("spend", "5.", False, True),
        ("spend", ".5", False, True),
        ("spend", "1e2", False, True),
        # Policy: both reject, although a raw Polars cast would accept these.
        ("clicks", "-3", False, False),
        ("spend", "-0.50", False, False),
        ("spend", "5.555", False, False),
    ],
)
def test_parsing_differences_between_stdlib_and_polars(tmp_path, column, value, stdlib_accepts, polars_accepts):
    source = tmp_path / "input.csv"
    row = {**BASE_ROW, column: value}
    source.write_text(",".join(BASE_ROW) + "\n" + ",".join(row.values()) + "\n", encoding="utf-8")

    assert streaming(source, strict=False).skipped == (0 if stdlib_accepts else 1)
    assert polars(source, strict=False, workers=1).skipped == (0 if polars_accepts else 1)


def test_row_with_extra_fields_fails_the_polars_run_but_is_skipped_by_stdlib(tmp_path):
    source = tmp_path / "input.csv"
    source.write_text(",".join(BASE_ROW) + "\n" + ",".join(BASE_ROW.values()) + ",EXTRA\n")

    assert streaming(source, strict=False).skipped == 1
    with pytest.raises(InputError, match="--strategy streaming"):
        polars(source, strict=False, workers=1)


def test_strict_polars_reports_the_same_first_bad_line_as_streaming(tmp_path):
    source = tmp_path / "input.csv"
    source.write_bytes(MALFORMED.replace(b"CMP001,x\n", b""))

    with pytest.raises(MalformedRowError) as streaming_error:
        streaming(source, strict=True)
    with pytest.raises(MalformedRowError) as polars_error:
        polars(source, strict=True, workers=1)

    assert polars_error.value.line == streaming_error.value.line == 4


def test_missing_column_gives_the_same_error_as_stdlib(tmp_path):
    source = tmp_path / "input.csv"
    source.write_text("campaign_id,date,impressions,clicks,conversions\nCMP001,2025-01-01,100,5,1\n")

    with pytest.raises(InputError) as streaming_error:
        streaming(source, strict=False)
    with pytest.raises(InputError) as polars_error:
        polars(source, strict=False, workers=1)

    assert str(polars_error.value) == str(streaming_error.value) == "missing required column: spend"


def test_cli_polars_strategy_writes_golden_reports(tmp_path):
    from aggregator import main

    assert main(["--input", str(FIXTURES / "small.csv"), "--output", str(tmp_path), "--strategy", "polars"]) == 0
    for name in ("top10_ctr.csv", "top10_cpa.csv"):
        assert (tmp_path / name).read_bytes() == (FIXTURES / f"small_{name}").read_bytes(), name
