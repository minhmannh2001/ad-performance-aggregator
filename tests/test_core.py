from fractions import Fraction

import pytest

from ad_aggregator.core import aggregate, format_half_up, parse_cents, top_by_cpa, top_by_ctr


@pytest.mark.parametrize(
    ("text", "cents"),
    [("10", 1000), ("10.5", 1050), ("10.50", 1050), ("0.07", 7), ("1394.62", 139462), (" 5.50", 550), ("5.50 ", 550)],
)
def test_parse_cents_is_exact(text, cents):
    assert parse_cents(text) == cents


@pytest.mark.parametrize(
    ("value", "places", "expected"),
    [
        (Fraction(1, 800), 4, "0.0013"),  # 0.00125: banker's rounding would give 0.0012
        (Fraction(1, 8), 2, "0.13"),  # 0.125: banker's rounding would give 0.12
        (Fraction(1001, 25000), 4, "0.0400"),
        (Fraction(2050, 100), 2, "20.50"),
    ],
)
def test_format_rounds_half_up(value, places, expected):
    assert format_half_up(value, places) == expected


def test_fewer_than_ten_campaigns_are_all_returned():
    totals = aggregate(["campaign_id", "date", "impressions", "clicks", "spend", "conversions"], [
        ["CMP001", "2025-01-01", "100", "5", "1.00", "1"],
        ["CMP002", "2025-01-01", "100", "3", "2.00", "1"],
    ]).totals

    assert [c.campaign_id for c in top_by_ctr(totals)] == ["CMP001", "CMP002"]
    assert [c.campaign_id for c in top_by_cpa(totals)] == ["CMP001", "CMP002"]
