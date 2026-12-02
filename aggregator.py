"""CLI: aggregate an ad-performance CSV by campaign and write the top-10 CTR and CPA reports."""

import argparse
import sys
from pathlib import Path

from ad_aggregator.core import InputError, top_by_cpa, top_by_ctr, write_report
from ad_aggregator.strategies import streaming


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--input", required=True, type=Path, help="ad-performance CSV file")
    parser.add_argument("--output", required=True, type=Path, help="directory for the report CSVs")
    args = parser.parse_args(argv)

    try:
        totals = streaming(args.input)
        args.output.mkdir(parents=True, exist_ok=True)
        write_report(args.output / "top10_ctr.csv", top_by_ctr(totals))
        write_report(args.output / "top10_cpa.csv", top_by_cpa(totals))
    except InputError as error:
        print(f"error: {error}", file=sys.stderr)
        return 1
    except OSError as error:
        print(f"error: {error.strerror}: {error.filename}", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
