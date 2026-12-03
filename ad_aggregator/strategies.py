"""Ways of reading the input CSV and feeding its rows to the aggregation core."""

import csv
from collections.abc import Iterator
from multiprocessing import Pool
from pathlib import Path

from ad_aggregator.core import Aggregation, MalformedRowError, aggregate, merge


def streaming(path: Path, strict: bool, workers: int = 1) -> Aggregation:
    """Single process, one row at a time: memory stays constant whatever the file size. workers is ignored."""
    with open(path, newline="", encoding="utf-8-sig") as file:
        rows = csv.reader(file)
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


def read_lines(path: Path, start: int, end: int) -> Iterator[str]:
    """Yield the decoded lines whose first byte lies in [start, end).

    A line that begins before `start` belongs to the previous range and is skipped; the last line may run past `end`.
    """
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
            yield line.decode("utf-8")


def _aggregate_range(task: tuple[Path, list[str], int, int, bool]) -> Aggregation:
    path, header, start, end, strict = task
    return aggregate(header, csv.reader(read_lines(path, start, end)), strict, first_line=1)


def parallel(path: Path, strict: bool, workers: int) -> Aggregation:
    """Split the file into one byte range per worker, aggregate the ranges in separate processes, merge in order.

    Results are consumed in file order, so in strict mode the reported error is the earliest one in the file.
    """
    header, ranges = byte_ranges(path, workers)
    if header is None:
        return Aggregation()
    tasks = [(path, header, start, end, strict) for start, end in ranges]
    parts: list[Aggregation] = []
    with Pool(workers) as pool:
        try:
            for part in pool.imap(_aggregate_range, tasks):
                parts.append(part)
        except MalformedRowError as error:  # line is local to its range: shift it like merge does
            raise MalformedRowError(error.line + 1 + sum(p.rows for p in parts), error.reason) from None
    return merge(parts)


STRATEGIES = {"streaming": streaming, "parallel": parallel}
