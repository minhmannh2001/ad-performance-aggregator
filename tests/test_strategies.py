import multiprocessing
from pathlib import Path

import pytest

from ad_aggregator.core import InputError
from ad_aggregator.strategies import byte_ranges, parallel, read_lines, streaming

FIXTURES = Path(__file__).parent / "fixtures"
SMALL = (FIXTURES / "small.csv").read_bytes()

HEADER = b"campaign_id,date,impressions,clicks,spend,conversions\n"
MALFORMED = HEADER + b"""CMP002,2025-01-01,1000,30,12.00,4
CMP001,x
CMP002,2025-01-02,1000,30,12.00,4
CMP001,2025-01-01,abc,50,10.00,5
CMP001,2025-01-01,1000,-3,10.00,5
CMP001,2025-01-01,1000,50,1.234,5
,2025-01-01,1000,50,10.00,5

CMP001,2025-01-01,1000,50,10.00,z
CMP003,2025-01-03,500,10,5.00,1
"""

VARIANTS = {
    "lf": SMALL,
    "crlf": SMALL.replace(b"\n", b"\r\n"),
    "bom": b"\xef\xbb\xbf" + SMALL,
    "no-trailing-newline": SMALL.rstrip(b"\n"),
}


@pytest.mark.parametrize("variant", VARIANTS)
def test_chunks_cover_every_data_line_exactly_once_for_any_chunk_count(tmp_path, variant):
    source = tmp_path / "input.csv"
    source.write_bytes(VARIANTS[variant])
    expected = VARIANTS[variant].decode("utf-8-sig").splitlines(keepends=True)[1:]

    for chunks in range(1, len(expected) + 3):
        header, ranges = byte_ranges(source, chunks)
        assert header == ["campaign_id", "date", "impressions", "clicks", "spend", "conversions"]
        assert len(ranges) == chunks
        lines = [line for start, end in ranges for line in read_lines(source, start, end)]
        assert lines == expected, f"{chunks} chunks"


@pytest.mark.parametrize("workers", [1, 2, 3, 4])
def test_parallel_matches_streaming_on_golden_fixture(workers):
    source = FIXTURES / "small.csv"

    assert parallel(source, strict=False, workers=workers) == streaming(source, strict=False)


AGREED = {
    **VARIANTS,
    "malformed": MALFORMED,
    "malformed-crlf": MALFORMED.replace(b"\n", b"\r\n"),
    "empty": b"",
    "header-only": HEADER,
}


@pytest.mark.parametrize("fixture", AGREED)
@pytest.mark.parametrize("workers", [2, 3, 4])
def test_parallel_matches_streaming_on_agreed_fixtures(tmp_path, fixture, workers):
    source = tmp_path / "input.csv"
    source.write_bytes(AGREED[fixture])

    assert parallel(source, strict=False, workers=workers) == streaming(source, strict=False)


@pytest.mark.parametrize("workers", [2, 3, 4])
def test_strict_parallel_reports_the_same_first_error_as_streaming(tmp_path, workers):
    source = tmp_path / "input.csv"
    source.write_bytes(MALFORMED.replace(b"CMP001,x\n", b""))  # first error is now further into the file

    with pytest.raises(InputError) as streaming_error:
        streaming(source, strict=True)
    with pytest.raises(InputError) as parallel_error:
        parallel(source, strict=True, workers=workers)

    assert str(streaming_error.value) == "line 4: invalid impressions: 'abc'"
    assert str(parallel_error.value) == str(streaming_error.value)


@pytest.mark.parametrize("variant", VARIANTS)
@pytest.mark.parametrize(
    "run", [lambda path, progress: streaming(path, False, progress=progress)]
    + [lambda path, progress, n=n: parallel(path, False, n, progress=progress) for n in (1, 3)],
    ids=["streaming", "parallel-1", "parallel-3"],
)
def test_progress_counter_reaches_the_file_size(tmp_path, variant, run):
    source = tmp_path / "input.csv"
    source.write_bytes(VARIANTS[variant])
    progress = multiprocessing.Value("q", 0)

    run(source, progress)

    assert progress.value == source.stat().st_size
