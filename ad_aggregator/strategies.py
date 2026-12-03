"""Ways of reading the input CSV and feeding its rows to the aggregation core."""

import csv
from collections.abc import Iterator
from multiprocessing import Pool
from multiprocessing.sharedctypes import Synchronized
from pathlib import Path

from ad_aggregator.core import (
    MAX_SKIP_EXAMPLES,
    Aggregation,
    CampaignTotals,
    InputError,
    MalformedRowError,
    aggregate,
    check_columns,
    merge,
)

# Progress is an optional shared counter of input bytes processed (multiprocessing.Value("q")), polled by the CLI.
Progress = Synchronized | None
PROGRESS_LINES = 65_536  # streaming: lines between counter updates
PROGRESS_BYTES = 1 << 20  # parallel: bytes between counter updates


def _counted(file, progress: Synchronized) -> Iterator[str]:
    for count, line in enumerate(file, 1):
        if count % PROGRESS_LINES == 0:
            progress.value = file.buffer.tell()
        yield line
    progress.value = file.buffer.tell()


def streaming(path: Path, strict: bool, workers: int = 1, progress: Progress = None) -> Aggregation:
    """Single process, one row at a time: memory stays constant whatever the file size. workers is ignored."""
    with open(path, newline="", encoding="utf-8-sig") as file:
        rows = csv.reader(file if progress is None else _counted(file, progress))
        return aggregate(next(rows, None), rows, strict)


def byte_ranges(path: Path, chunks: int) -> tuple[list[str] | None, list[tuple[int, int]]]:
    """Read the header and split the data part of the file into `chunks` equal byte ranges.

    A range owns every line whose first byte lies in [start, end); see read_lines.
    The header is None for a completely empty file.
    """
    with open(path, "rb") as file:
        raw_header = file.readline()
        size = file.seek(0, 2)
    header = next(csv.reader([raw_header.decode("utf-8-sig")])) if raw_header else None
    start = len(raw_header)
    bounds = [start + (size - start) * i // chunks for i in range(chunks + 1)]
    return header, list(zip(bounds, bounds[1:]))


def read_lines(path: Path, start: int, end: int, progress: Progress = None) -> Iterator[str]:
    """Yield the decoded lines whose first byte lies in [start, end).

    A line that begins before `start` belongs to the previous range and is skipped; the last line may run past `end`.
    progress, if given, grows by exactly end - start over the whole read.
    """
    reported = start
    next_report = start + PROGRESS_BYTES if progress is not None else end
    # ponytail: assumes one record per physical line; a quoted field containing a newline can be split across
    # ranges. The schema never has such fields; use the streaming strategy for input that does.
    with open(path, "rb") as file:
        if start > 0:
            file.seek(start - 1)
            if file.read(1) != b"\n":
                start += len(file.readline())
        position = start
        while position < end:
            line = file.readline()
            if not line:
                break
            position += len(line)
            if position >= next_report and progress is not None:
                with progress.get_lock():
                    progress.value += min(position, end) - reported
                reported, next_report = min(position, end), position + PROGRESS_BYTES
            yield line.decode("utf-8")
    if progress is not None:
        with progress.get_lock():
            progress.value += end - reported


_worker_progress: Progress = None


def _init_worker(progress: Progress) -> None:
    global _worker_progress
    _worker_progress = progress


def _aggregate_range(task: tuple[Path, list[str], int, int, bool]) -> Aggregation:
    path, header, start, end, strict = task
    return aggregate(header, csv.reader(read_lines(path, start, end, _worker_progress)), strict, first_line=1)


def parallel(path: Path, strict: bool, workers: int, progress: Progress = None) -> Aggregation:
    """Split the file into one byte range per worker, aggregate the ranges in separate processes, merge in order.

    Results are consumed in file order, so in strict mode the reported error is the earliest one in the file.
    """
    header, ranges = byte_ranges(path, workers)
    if header is None:
        return Aggregation()
    if progress is not None:
        progress.value = ranges[0][0]  # the header, read here
    tasks = [(path, header, start, end, strict) for start, end in ranges]
    parts: list[Aggregation] = []
    with Pool(workers, initializer=_init_worker, initargs=(progress,)) as pool:
        try:
            for part in pool.imap(_aggregate_range, tasks):
                parts.append(part)
        except MalformedRowError as error:  # line is local to its range: shift it like merge does
            raise MalformedRowError(error.line + 1 + sum(p.rows for p in parts), error.reason) from None
    return merge(parts)


def polars(path: Path, strict: bool, workers: int = 1, progress: Progress = None) -> Aggregation:
    """Polars lazy query (columnar, multi-threaded): a library reference point. workers and progress are ignored:
    the query runs as one opaque collect, so there is no progress to report.

    Values are parsed by Polars' own casts, so syntax leniency differs from the stdlib parser (see the README).
    The malformed-row policy itself is enforced here: negatives and spend with more than 2 decimals are rejected
    instead of being cast (Polars would accept -3 and round 5.555 to 5.56).
    """
    try:
        import polars as pl
    except ImportError:
        raise InputError("--strategy polars needs Polars: pip install -r requirements-dev.txt") from None

    header, _ = byte_ranges(path, 1)
    if header is None:
        return Aggregation()
    check_columns(header)
    counts = {name: pl.col(name).cast(pl.Int64, strict=False) for name in ("impressions", "clicks", "conversions")}
    spend = pl.col("spend").cast(pl.Decimal(20, 2), strict=False)
    valid = (
        (pl.col("campaign_id").fill_null("") != "")
        & pl.all_horizontal([value.is_not_null() & (value >= 0) for value in counts.values()])
        & spend.is_not_null()
        & (spend >= 0)
        & ~pl.col("spend").str.contains(r"\.\d{3,}")
    ).fill_null(False)
    rows = pl.scan_csv(path, infer_schema=False).with_row_index("line", offset=2).with_columns(valid=valid)

    def collect(query: pl.LazyFrame) -> pl.DataFrame:
        # Streaming engine keeps memory bounded. Projection pushdown off: otherwise Polars skips parsing unused
        # trailing fields and silently accepts rows with more fields than the header.
        try:
            return query.collect(engine="streaming", optimizations=pl.QueryOptFlags(projection_pushdown=False))
        except pl.exceptions.ComputeError as error:  # e.g. a row with more fields than the header
            raise InputError(f"Polars cannot read this file ({str(error).splitlines()[0]}); "
                             "use --strategy streaming to skip such rows") from None

    # One pass over the file: per (campaign, valid) group, the sums and the group's size.
    groups = collect(rows.group_by("campaign_id", "valid").agg(
        *(value.sum() for value in counts.values()),
        (spend.sum() * 100).cast(pl.Int64).alias("spend_cents"),
        pl.len().alias("rows"),
    ))
    result = Aggregation()
    for group in groups.iter_rows(named=True):
        result.rows += group["rows"]
        if group["valid"]:
            result.totals[group["campaign_id"]] = CampaignTotals(
                group["campaign_id"], group["impressions"], group["clicks"], group["spend_cents"], group["conversions"]
            )
        else:
            result.skipped += group["rows"]
    if result.skipped:  # second pass only for files with bad rows: their first line numbers
        bad_lines = collect(rows.filter(~pl.col("valid")).select("line").sort("line").head(MAX_SKIP_EXAMPLES))["line"]
        result.skip_examples = [(line, "rejected by Polars parsing") for line in bad_lines]
    if strict and result.skip_examples:
        raise MalformedRowError(*result.skip_examples[0])
    return result


STRATEGIES = {"streaming": streaming, "parallel": parallel, "polars": polars}
