"""Per-campaign aggregation, ranking and report writing.

Pure logic: it receives already-split CSV rows and knows nothing about how they were read.
"""

import csv
from collections.abc import Iterable
from dataclasses import dataclass, field
from fractions import Fraction
from operator import itemgetter
from pathlib import Path

INPUT_COLUMNS = ("campaign_id", "impressions", "clicks", "spend", "conversions")

MAX_SKIP_EXAMPLES = 5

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


class MalformedRowError(InputError):
    """A malformed row met in strict mode."""

    def __init__(self, line: int, reason: str):
        super().__init__(line, reason)  # keep both in args so the error survives pickling between processes
        self.line = line
        self.reason = reason

    def __str__(self) -> str:
        return f"line {self.line}: {self.reason}"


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


@dataclass
class Aggregation:
    """Per-campaign totals, plus the rows that were skipped on the way."""

    totals: dict[str, CampaignTotals] = field(default_factory=dict)
    rows: int = 0
    skipped: int = 0
    skip_examples: list[tuple[int, str]] = field(default_factory=list)  # (line number, reason)


def parse_cents(text: str) -> int:
    """Parse a non-negative amount with at most 2 decimals into integer cents, without going through float.
    Surrounding whitespace is ignored, as int() does for the count columns.

    Raises ValueError for anything else (e.g. '1.234', '-0.50', '5.', 'ten').
    """
    whole, dot, fraction = text.strip().partition(".")
    if "-" in whole or (dot and not (len(fraction) in (1, 2) and fraction.isdecimal())):
        raise ValueError(f"invalid amount: {text!r}")
    return int(whole) * 100 + int(fraction.ljust(2, "0"))


def _parse_count(name: str, text: str) -> int:
    try:
        value = int(text)
    except ValueError:
        raise ValueError(f"invalid {name}: {text!r}") from None
    if value < 0:
        raise ValueError(f"negative {name}: {text!r}")
    return value


def _parse_spend(text: str) -> int:
    try:
        return parse_cents(text)
    except ValueError:
        raise ValueError(f"invalid spend: {text!r}") from None


def check_columns(header: list[str]) -> None:
    """Raise InputError naming every required column missing from header."""
    missing = [name for name in INPUT_COLUMNS if name not in header]
    if missing:
        raise InputError(f"missing required column: {', '.join(missing)}")


def aggregate(
    header: list[str] | None, rows: Iterable[list[str]], strict: bool = False, first_line: int = 2
) -> Aggregation:
    """Sum rows per campaign. Columns are found by name in header; extra columns are ignored.

    Malformed rows are skipped and counted; the first few are kept as (line number, reason) examples.
    With strict, the first malformed row raises MalformedRowError instead.
    first_line is the line number of the first row (2 = right after the header); line numbers assume one record
    per physical line.
    header is None for a completely empty file, which yields no campaigns.
    """
    result = Aggregation()
    if header is None:
        return result
    check_columns(header)
    width = len(header)
    pick = itemgetter(*(header.index(name) for name in INPUT_COLUMNS))
    totals = result.totals
    line = first_line - 1  # stays here when there are no rows
    for line, row in enumerate(rows, start=first_line):
        try:
            if len(row) != width:
                raise ValueError(f"expected {width} fields, got {len(row)}")
            campaign_id, impressions, clicks, spend, conversions = pick(row)
            if not campaign_id:
                raise ValueError("empty campaign_id")
            impressions = _parse_count("impressions", impressions)
            clicks = _parse_count("clicks", clicks)
            spend_cents = _parse_spend(spend)
            conversions = _parse_count("conversions", conversions)
        except ValueError as problem:
            if strict:
                raise MalformedRowError(line, str(problem)) from None
            result.skipped += 1
            if len(result.skip_examples) < MAX_SKIP_EXAMPLES:
                result.skip_examples.append((line, str(problem)))
            continue
        campaign = totals.get(campaign_id)
        if campaign is None:
            campaign = totals[campaign_id] = CampaignTotals(campaign_id)
        campaign.impressions += impressions
        campaign.clicks += clicks
        campaign.spend_cents += spend_cents
        campaign.conversions += conversions
    result.rows = line - first_line + 1
    return result


def merge(parts: Iterable[Aggregation]) -> Aggregation:
    """Combine aggregations of consecutive chunks of one file, given in file order.

    Each part numbers its lines from 1; skip examples are shifted to file line numbers (header = line 1).
    """
    merged = Aggregation()
    for part in parts:
        offset = 1 + merged.rows
        for campaign_id, campaign in part.totals.items():
            total = merged.totals.get(campaign_id)
            if total is None:
                total = merged.totals[campaign_id] = CampaignTotals(campaign_id)
            total.impressions += campaign.impressions
            total.clicks += campaign.clicks
            total.spend_cents += campaign.spend_cents
            total.conversions += campaign.conversions
        merged.rows += part.rows
        merged.skipped += part.skipped
        merged.skip_examples.extend((line + offset, reason) for line, reason in part.skip_examples)
    del merged.skip_examples[MAX_SKIP_EXAMPLES:]
    return merged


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
