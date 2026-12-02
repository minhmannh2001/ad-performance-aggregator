"""CLI: aggregate an ad-performance CSV by campaign and write the top-10 CTR and CPA reports."""

import argparse
import sys
import time
from pathlib import Path

from ad_aggregator.core import InputError, top_by_cpa, top_by_ctr, write_report
from ad_aggregator.strategies import streaming


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--input", required=True, type=Path, help="ad-performance CSV file")
    parser.add_argument("--output", required=True, type=Path, help="directory for the report CSVs")
    parser.add_argument("--strict", action="store_true", help="fail on the first malformed row instead of skipping")
    args = parser.parse_args(argv)

    started = time.perf_counter()
    try:
        result = streaming(args.input, args.strict)
        args.output.mkdir(parents=True, exist_ok=True)
        write_report(args.output / "top10_ctr.csv", top_by_ctr(result.totals))
        write_report(args.output / "top10_cpa.csv", top_by_cpa(result.totals))
    except InputError as error:
        print(f"error: {error}", file=sys.stderr)
        return 1
    except OSError as error:
        print(f"error: {error.strerror}: {error.filename}", file=sys.stderr)
        return 1

    for example in result.skip_examples:
        print(f"skipped {example}", file=sys.stderr)
    if result.skipped > len(result.skip_examples):
        print(f"... and {result.skipped - len(result.skip_examples)} more skipped rows", file=sys.stderr)
    elapsed = time.perf_counter() - started
    print(f"processed {result.rows} rows, skipped {result.skipped}, in {elapsed:.2f}s", file=sys.stderr)
    print(f"wrote {args.output / 'top10_ctr.csv'}, {args.output / 'top10_cpa.csv'}", file=sys.stderr)
    return 0


if __name__ == "__main__":
    sys.exit(main())
