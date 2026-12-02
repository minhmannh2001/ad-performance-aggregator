"""Per-campaign aggregation, ranking and report writing.

Pure logic: it receives already-split CSV rows and knows nothing about how they were read.
"""

import csv
from collections.abc import Iterable
from dataclasses import dataclass
from fractions import Fraction
from operator import itemgetter
from pathlib import Path

INPUT_COLUMNS = ("campaign_id", "impressions", "clicks", "spend", "conversions")

REPORT_HEADER = [
    "campaign_id",
    "total_impressions",
    "total_clicks",
    "total_spend",
    "total_conversions",
    "CTR",
    "CPA",
]


class InputError(Exception):
    """The input cannot be processed as an ad-performance CSV."""


@dataclass(slots=True)
class CampaignTotals:
    campaign_id: str
    impressions: int = 0
    clicks: int = 0
    spend_cents: int = 0
    conversions: int = 0

    @property
    def ctr(self) -> Fraction | None:
        """None when the campaign has no impressions."""
        if self.impressions == 0:
            return None
        return Fraction(self.clicks, self.impressions)

    @property
    def cpa(self) -> Fraction | None:
        """None when the campaign has no conversions."""
        if self.conversions == 0:
            return None
        return Fraction(self.spend_cents, 100 * self.conversions)


def parse_cents(text: str) -> int:
    """Parse a decimal amount with at most 2 decimals into integer cents, without going through float."""
    whole, _, fraction = text.partition(".")
    return int(whole) * 100 + int(fraction.ljust(2, "0"))


def aggregate(header: list[str] | None, rows: Iterable[list[str]]) -> dict[str, CampaignTotals]:
    """Sum rows per campaign. Columns are found by name in header; extra columns are ignored.

    header is None for a completely empty file, which yields no campaigns.
    """
    if header is None:
        return {}
    missing = [name for name in INPUT_COLUMNS if name not in header]
    if missing:
        raise InputError(f"missing required column: {', '.join(missing)}")
    pick = itemgetter(*(header.index(name) for name in INPUT_COLUMNS))
    totals: dict[str, CampaignTotals] = {}
    for campaign_id, impressions, clicks, spend, conversions in map(pick, rows):
        campaign = totals.get(campaign_id)
        if campaign is None:
            campaign = totals[campaign_id] = CampaignTotals(campaign_id)
        campaign.impressions += int(impressions)
        campaign.clicks += int(clicks)
        campaign.spend_cents += parse_cents(spend)
        campaign.conversions += int(conversions)
    return totals


def top_by_ctr(totals: dict[str, CampaignTotals], n: int = 10) -> list[CampaignTotals]:
    """Highest CTR first, ranked on exact values; ties broken by campaign_id. Campaigns without CTR are left out."""
    with_ctr = [c for c in totals.values() if c.ctr is not None]
    return sorted(with_ctr, key=lambda c: (-c.ctr, c.campaign_id))[:n]


def top_by_cpa(totals: dict[str, CampaignTotals], n: int = 10) -> list[CampaignTotals]:
    """Lowest CPA first, ranked on exact values; ties broken by campaign_id. Campaigns without CPA are left out."""
    with_cpa = [c for c in totals.values() if c.cpa is not None]
    return sorted(with_cpa, key=lambda c: (c.cpa, c.campaign_id))[:n]


def format_half_up(value: Fraction | None, places: int) -> str:
    """Format a non-negative exact value rounded half up, e.g. 0.125 -> '0.13' at 2 places; None -> ''."""
    if value is None:
        return ""
    scaled = value * 10**places
    units = (2 * scaled.numerator + scaled.denominator) // (2 * scaled.denominator)
    whole, fraction = divmod(units, 10**places)
    return f"{whole}.{fraction:0{places}d}"


def write_report(path: Path, campaigns: list[CampaignTotals]) -> None:
    with open(path, "w", newline="", encoding="utf-8") as file:
        writer = csv.writer(file, lineterminator="\n")
        writer.writerow(REPORT_HEADER)
        for c in campaigns:
            writer.writerow([
                c.campaign_id,
                c.impressions,
                c.clicks,
                format_half_up(Fraction(c.spend_cents, 100), 2),
                c.conversions,
                format_half_up(c.ctr, 4),
                format_half_up(c.cpa, 2),
            ])
