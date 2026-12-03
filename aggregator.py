"""CLI: aggregate an ad-performance CSV by campaign and write the top-10 CTR and CPA reports."""

import argparse
import multiprocessing
import os
import sys
import threading
import time
from pathlib import Path

from ad_aggregator.core import InputError, top_by_cpa, top_by_ctr, write_report
from ad_aggregator.strategies import STRATEGIES

DEFAULT_OUTPUT = Path(__file__).resolve().parent / "results"
MB = 1024 * 1024


def show_progress(progress, total: int, done: threading.Event) -> None:
    """Redraw one stderr line with the share of input bytes processed until done is set, then draw it once more."""
    while True:
        finished = done.wait(0.5)
        percent = 100 * progress.value // total if total else 100
        print(f"\rprogress: {percent:3d}% ({progress.value / MB:,.0f} / {total / MB:,.0f} MB)",
              end="", file=sys.stderr, flush=True)
        if finished:
            print(file=sys.stderr)
            return


def positive_int(text: str) -> int:
    value = int(text)
    if value < 1:
        raise argparse.ArgumentTypeError(f"must be at least 1, got {value}")
    return value


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--input", required=True, type=Path, help="ad-performance CSV file")
    parser.add_argument("--output", type=Path, default=DEFAULT_OUTPUT,
                        help="directory for the report CSVs (default: results/ in the repo root)")
    parser.add_argument("--strict", action="store_true", help="fail on the first malformed row instead of skipping")
    parser.add_argument("--strategy", choices=STRATEGIES, default="parallel", help="processing strategy (default: %(default)s)")
    parser.add_argument("--workers", type=positive_int, default=os.cpu_count(),
                        help="processes for the parallel strategy (default: CPU count, %(default)s)")
    parser.add_argument("--progress", action="store_true", help="show the share of the input processed on stderr")
    args = parser.parse_args(argv)

    how = f"parallel, {args.workers} workers" if args.strategy == "parallel" else args.strategy
    if not args.progress:
        notice = "; progress is off to keep logs clean, add --progress to show it"
    elif args.strategy == "polars":
        notice = "; progress is not available for --strategy polars (it runs as one Polars query)"
    else:
        notice = ""
    print(f"aggregating {args.input} ({how}){notice}", file=sys.stderr)
    started = time.perf_counter()
    try:
        result = run_strategy(args)
        args.output.mkdir(parents=True, exist_ok=True)
        write_report(args.output / "top10_ctr.csv", top_by_ctr(result.totals))
        write_report(args.output / "top10_cpa.csv", top_by_cpa(result.totals))
    except InputError as error:
        print(f"error: {error}", file=sys.stderr)
        return 1
    except OSError as error:
        print(f"error: {error.strerror}: {error.filename}", file=sys.stderr)
        return 1

    for line, reason in result.skip_examples:
        print(f"skipped line {line}: {reason}", file=sys.stderr)
    if result.skipped > len(result.skip_examples):
        print(f"... and {result.skipped - len(result.skip_examples)} more skipped rows", file=sys.stderr)
    elapsed = time.perf_counter() - started
    print(f"processed {result.rows} rows, skipped {result.skipped}, in {elapsed:.2f}s ({how})", file=sys.stderr)
    print(f"wrote {args.output / 'top10_ctr.csv'}, {args.output / 'top10_cpa.csv'}", file=sys.stderr)
    return 0


def run_strategy(args: argparse.Namespace):
    """Run the chosen strategy, drawing progress from a background thread when asked and supported."""
    if not args.progress or args.strategy == "polars":
        return STRATEGIES[args.strategy](args.input, args.strict, args.workers)
    total = args.input.stat().st_size
    progress = multiprocessing.Value("q", 0)
    done = threading.Event()
    drawer = threading.Thread(target=show_progress, args=(progress, total, done))
    drawer.start()
    try:
        return STRATEGIES[args.strategy](args.input, args.strict, args.workers, progress=progress)
    finally:  # also on errors, so an error message starts on its own line
        done.set()
        drawer.join()


if __name__ == "__main__":
    sys.exit(main())
