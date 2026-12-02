"""Ways of reading the input CSV and feeding its rows to the aggregation core."""

import csv
from pathlib import Path

from ad_aggregator.core import Aggregation, aggregate


def streaming(path: Path, strict: bool) -> Aggregation:
    """Single process, one row at a time: memory stays constant whatever the file size."""
    with open(path, newline="", encoding="utf-8-sig") as file:
        rows = csv.reader(file)
        return aggregate(next(rows, None), rows, strict)
