# Ad Performance Aggregator — FV-SEC001 challenge submission

CLI that aggregates a ~1GB ad-performance CSV by `campaign_id` and writes
`results/top10_ctr.csv` and `results/top10_cpa.csv`.

- Spec: [docs/challenge.md](docs/challenge.md) (copy of the official README, the source of truth)
- How to submit: [docs/submission-guide.md](docs/submission-guide.md)

## Data

`scripts/fetch_data.sh` downloads the dataset, verifies SHA-256, unzips to `data/ad_data.csv`.
`data/` is git-ignored: never commit the dataset (1GB, over GitHub's 100MB limit).

Facts measured on the real file:
- 1,043,304,870 bytes, 26,843,544 data rows plus header, **CRLF line endings**
- Only 50 campaigns (`CMP001`–`CMP050`), dates 2025-01-01..2025-06-30; (campaign, date) pairs repeat — sum every row
- Clean: no malformed rows, no zero impressions, no clicks > impressions
- 326,361 rows have conversions = 0, but no campaign has zero total conversions,
  so the CPA = null path is only exercised by tests
- CTRs are all ≈0.0275 (top 12 span 0.027494–0.027521) and CPAs ≈19.29–19.34: values differ only
  in the 5th–6th decimal, so ranking MUST use unrounded values (rounded CTRs are nearly all `0.0275`)
- Float64 spend sums match exact integer-cent sums after 2-decimal rounding for all 50 campaigns
- `spend` has at most 2 decimals (integer cents are exact); per-campaign impression totals reach 1.37e10 (needs 64-bit ints)

## Decisions made

- Standalone repo (not a fork of the challenge repo); output CSVs in `results/` are committed
- Reviewers reproduce the input with `scripts/fetch_data.sh`
- Language: Python (candidate's strongest language, listed in the JD).
  Baseline measured (Py 3.11, single process, streaming): `csv.reader` 19.4s,
  `bytes.split` 15.3s, both ~12MB peak RSS
- Approach: iterative. Start brute force with stdlib only, then optimize stage by stage
  (e.g. read-all-into-RAM → generator streaming → ...), benchmarking time + peak RAM at every stage.
  Each approach stays selectable via a CLI strategy option; default = the best one
- Final strategies: `streaming` (generator, stdlib csv), `parallel` (byte-offset chunks,
  multiprocessing, merge), plus one library-based strategy used as a benchmark reference.
  No `inmemory` strategy in final code (too wasteful); dispatch via plain dict, no class hierarchy
- Library strategy: Polars only (optional dependency, imported inside the strategy, clear error if missing)
- In-memory approach is NOT implemented at all: README explains why (estimated 3–12GB RAM)
- Deliverables: code, how to run, solution write-up (README), output CSVs from the real run
- Numeric contract: counts as `int`, spend as integer cents (Polars: `pl.Decimal(scale=2)`), never float sums.
  Rank on exact CTR/CPA, tie-break `campaign_id` ascending. Output: spend 2dp, CTR 4dp, CPA 2dp,
  `ROUND_HALF_UP` via `Decimal` (matches the spec's sample format; README explains why many CTRs print `0.0275`).
  CPA null (total conversions = 0) = empty CSV cell, excluded from top CPA, still eligible for top CTR.
  Must be handled and tested even though the real dataset never hits it (solution may run on other datasets)
- Parsing: each side keeps its NATIVE parser: stdlib (`int()`, our integer-cents spend parser) shared by
  `streaming`/`parallel`, and Polars' own casts. They may diverge on edge inputs (`" 12"`, `"+5"`, `"1_000"`,
  Unicode digits, spend `5.555`). Candidate wants to observe the real differences by running tests first,
  then pin the observed behavior in a "divergence" test and document it in a README table
  - Spike result (issue #9, 2026-12-03, Polars 1.42.1, read as Utf8 + `cast(strict=False)`):
    - Policy violations by raw Polars casts: accepts negatives (`-3`, `-0.50`) and ROUNDS spend `5.555` to 556 cents.
      Decision: the Polars strategy enforces the policy itself (reject negatives; reject spend with >2 decimals
      by checking the raw string before casting). "Native parser" applies to syntax only, never to the policy
    - Syntax leniency differences (kept, pinned by the characterization test, README table): stdlib accepts
      surrounding spaces, `1_000`, Unicode digits; Polars rejects them. Polars accepts spend `5.`, `.5`, `1e2`;
      stdlib rejects them
    - stdlib inconsistency found: spend `" 5.50"` accepted but `"5.50 "` rejected. Decision: `parse_cents`
      strips surrounding whitespace (consistent with `int()` for counts); first TDD step of issue #10
  - Polars strategy (issue #10): reports the same rows/skipped/line numbers as stdlib (row index + 2; blank and
    short lines become null rows), but a generic reason "rejected by Polars parsing". A row with MORE fields
    than the header fails the whole Polars run (`InputError`, hint to use `--strategy streaming`) instead of
    being skipped; this needs projection pushdown OFF, otherwise Polars silently ignores unparsed trailing fields.
    Performance: `collect_all` over 3 queries re-scanned the file 3× (6.1s); one `group_by(campaign_id, valid)`
    pass took 4.1s but ~5GB RAM, because `pl.col("line").head(5)` in the aggregation is not streamable and
    forced the in-memory engine. Now: streaming engine, sums only (~1.0s, ~1.4GB on the real file); the first
    bad line numbers come from a second small query (`sort("line").head(5)`) run only when rows were skipped
- Malformed-input policy (intended for all strategies; cross-strategy equality enforced only on "agreed" fixtures,
  stdlib-vs-Polars edge cases live in the divergence test):
  - Header: read with `utf-8-sig` (strip BOM), map columns by name, missing required column = fail fast, exit ≠ 0
  - Bad row (wrong column count, unparsable/empty/negative number, empty `campaign_id`, spend with >2 decimals):
    skip it, count it, print total skipped + first few examples with line numbers to stderr.
    `--strict` flag: fail on the first bad row instead
  - `date` is NOT validated: it takes no part in any computation, so rejecting rows over it would drop valid metrics
  - Logical constraints (clicks > impressions, conversions > clicks) are NOT enforced: they are business rules the
    spec never states; inventing them risks discarding legitimate data. README states both choices
  - Campaign with total impressions = 0: CTR null (empty cell), excluded from top CTR (mirrors CPA null)
  - Empty file / header only: write both CSVs with header only, exit 0
  - Polars: read numeric columns as strings, cast with `strict=False`, filter nulls so skip counts match stdlib
- CLI: `python aggregator.py --input F [--output DIR] [--strategy parallel|streaming|polars] [--workers N] [--strict] [--progress]`
  - `argparse`; entry point `aggregator.py` at repo root so the spec's sample command runs verbatim
  - Default strategy fixed to `parallel` (stdlib, runs right after clone, deterministic). Not auto-picking
    `polars` when installed: environment-dependent behavior is hard to debug. Polars is opt-in for comparison
  - `--workers` defaults to `os.cpu_count()`, only used by `parallel`
  - `--output` defaults to `results/` in the repo root (next to `aggregator.py`, not the cwd); in Docker that is
    `/app/results` inside the container, so the documented command still passes `--output`
  - Output dir auto-created, files overwritten; no atomic write (rerun is the recovery)
  - Exit codes: 0 success (even with skipped rows), 1 data/IO error (missing file, missing column,
    `--strict` hit), 2 bad arguments (argparse). One-line stderr message, no traceback
  - Final summary to stderr: rows processed, rows skipped, elapsed time, output paths
  - Progress (changed after submission review, 2026-12-03): off by default; the first stderr line says what is
    running and that `--progress` shows progress. `--progress`: strategies bump a shared `multiprocessing.Value`
    byte counter (`streaming` every 65,536 lines via `file.buffer.tell()`, `parallel` workers every 1MB of their
    range, set through the Pool initializer); a CLI thread redraws `progress: N% (x / y MB)` every 0.5s with `\r`.
    Polars has no progress (one opaque collect): says so. Overhead within run-to-run noise on the real file
- `parallel` strategy:
  - Split (file size − header) into N equal byte ranges; a chunk owns every line whose first byte is in
    `[start, end)`. Worker seeks to `start`, drops the partial line unless `start` follows `\n`, reads until a
    line starts at ≥ `end`. Tested by splitting a small file for every N in 1..rows+2 and comparing to `streaming`
  - Worker opens binary, yields decoded lines of its range into the SAME `csv.reader` + parse/aggregate code
    as `streaming`; `parallel` only adds chunking, pool, merge
  - Chunks = workers (data is uniform, no finer load balancing)
  - Worker returns (aggregate, line count, errors with local line numbers); main converts to global line numbers
    so error messages match `streaming`
  - `--strict`: worker raises, pool propagates. Results are consumed with `imap` in chunk order, so the reported
    error is the earliest in the file, identical to `streaming` (better than the feared "first detected")
  - Known limit: quoted fields containing newlines break byte splitting. Not handled (schema never has them);
    `ponytail:` comment + README point to `--strategy streaming` for such input
  - No small-file threshold; `if __name__ == "__main__"` guard required (macOS `spawn`)
- Layout: `aggregator.py` (CLI) · `ad_aggregator/core.py` (pure: parse/validate, aggregate, merge, metrics,
  ranking, CSV write) · `ad_aggregator/strategies.py` (streaming, parallel, polars + `STRATEGIES` dict) ·
  `tests/test_core.py`, `tests/test_strategies.py`, `tests/test_cli.py` · `results/` and `benchmarks/` committed
- Python ≥ 3.11 (local 3.11.9; Docker `python:3.11-slim`). Core has zero deps; `requirements-dev.txt` = pytest, polars.
  No pyproject/packaging/uv, no ruff, no mypy, no pre-commit, no GitHub Actions. Type hints yes
- Tests:
  - `test_core.py`: row parsing (parametrized), `ROUND_HALF_UP` at boundaries vs `round()`, null CTR/CPA rendering
    and exclusion, tie-break, < 10 campaigns, ranking by exact value when rounded values tie (the `0.0275` case)
  - Golden fixture `tests/fixtures/small.csv` (~15–20 rows) with hand-computed expected CSVs, byte-for-byte compare
  - `test_strategies.py`: equality of results + skip counts on agreed fixtures (clean, malformed, CRLF, LF, BOM,
    no trailing newline, empty, header-only); `parallel` for every N in 1..rows+2 == `streaming`; `--strict` in all
    strategies with matching line numbers; divergence test for stdlib vs Polars; Polars via `pytest.importorskip`
  - `test_cli.py`: subprocess; exit codes 0/1/2, missing file, missing column (one line, no traceback), output dir
  - `test_docker.py`: marked `docker`, deselected by default; run with `pytest -m docker` (daemon needed). Golden run
    with `--user` ownership check, no Polars in image, build context listed via a `COPY . /ctx` probe (BuildKit
    transfers context incrementally, so its size line is unreliable); real-data run marked `docker` + `real_data`
  - Real-data regression: skip if `data/ad_data.csv` absent; `parallel` output must equal committed `results/`.
    Marked `real_data` and deselected by default (`addopts` in `pytest.ini`) so TDD loops stay fast;
    run with `pytest -m real_data` (README + final check list it)
  - Workflow: full TDD (red-green-refactor via `/tdd`) for everything, incl. Polars strategy and CLI.
    Only exception by nature: the divergence test. Observe stdlib vs Polars behavior first in a scratch spike,
    then pin it as a characterization test (it passes on first run; that is expected)
- Benchmarking (`scripts/benchmark.py`, `psutil` in dev deps only):
  - Runs the CLI as a subprocess, samples summed RSS of the whole process tree every ~50ms (peak total RSS)
    + wall time. Why: `ru_maxrss`/`/usr/bin/time -l` report the largest single child, not concurrent total
  - Known limits (state in README): can miss spikes < 50ms; summed RSS double-counts shared interpreter pages
  - 1 warm-up run, then median of 3 (warm page cache). No cold-cache runs (needs `sudo purge`), say so
  - `parallel` also measured at `--workers` 1, 2, 4, 8, 10 (scaling curve)
  - Log records CPU, cores, RAM, OS, Python + Polars versions, disk type
  - Output `benchmarks/<YYYY-MM-DD>-<stage>.md`, committed; README summarizes final table, links stage logs
  - Main code only prints elapsed time; no memory measurement inside the solution
  - Native benchmarks only; Docker (VM on macOS) only proves it runs
- Docker (done LAST, after the solution runs locally): `python:3.11-slim`, copies only `aggregator.py` +
  `ad_aggregator/`, stdlib runtime only (no polars/pytest/psutil), `ENTRYPOINT ["python", "aggregator.py"]`.
  Data mounted read-only (`-v data:/data:ro`), results mounted. `.dockerignore` excludes `data/` (else 1GB build
  context), `.git`, `tests/`, `results/`, `benchmarks/`. No `USER`; README suggests `--user "$(id -u):$(id -g)"`.
  README notes `os.cpu_count()` ignores `--cpus` limits, so pass `--workers` explicitly in limited containers

- Stage plan (tests green before moving on):
  1. `requirements-dev.txt`, golden fixture + hand-computed expected CSVs
  2. `core.py` (TDD): parse, aggregate, merge, metrics, rounding, ranking, CSV write
  3. `streaming` + `aggregator.py` CLI (TDD); first real-file run produces `results/`
  4. `scripts/benchmark.py`; benchmark `streaming`
  5. `parallel` (TDD chunk boundaries), made default; cross-strategy tests; benchmark + workers scaling
  6. stdlib-vs-Polars divergence spike, `polars` strategy (TDD), characterization test; benchmark Polars
  7. README, Dockerfile, `.dockerignore`, Docker smoke run
  8. Regenerate `PROMPTS.md`, full `pytest`
- README (English): summary + top-10 tables (explain the `0.0275` rows, show 6-decimal CTR); quick start;
  usage + exit codes; design decisions (streaming, why no in-memory, parallel + multiline-field limit,
  numeric contract, malformed-row policy incl. no date/logic validation); benchmarks (stages, scaling, machine,
  method + limits); stdlib vs Polars parsing differences; testing; Docker; libraries; known limitations; AI usage
- Commits: straight to `main`, Conventional Commits stating what changed and its effect; test + code in the same
  commit per green step so every commit passes. Commit only when the candidate asks

## Open questions

None blocking. Follow-ups to improve later:

- **`parallel` timings vary a lot on Apple M4 (4 P-cores + 6 E-cores)** (found in issue #8, 2026-12-03).
  `streaming` is stable (~26.6–28.5s), but the same `parallel` config swings run to run: 10 workers took 5.4s
  (several runs) and 10–13s (others); 2 workers 15.9–66.7s within one 5-run case; 4 workers slower than 2 at
  times. Ruled out: background apps (closed, swap ~450MB), thermal throttling (no warnings, single-core speed
  unchanged), stragglers from equal chunks (workers×8 chunks with `imap` gave no gain, scratch experiment).
  Unproven hypothesis: macOS places worker processes on P vs E cores differently between runs (E-cores are
  several times slower for this workload). Next steps: watch `sudo powermetrics --samplers cpu_power` during a
  run; try `taskpolicy`/QoS; compare on a homogeneous-core Linux box. README reports the observed range honestly
  instead of a single best number. Benchmark logs now record load average + swap before measuring

## PROMPTS.md

The challenge asks for raw, unedited prompts. Regenerate before each submission commit:

```bash
scripts/export_prompts.py > PROMPTS.md
```

Exports only sessions run in this repo. Never hand-edit PROMPTS.md.

Each prompt is followed by a summary of the assistant's text replies in that turn (decided 2026-12-03).
Summaries are written by Claude Code itself in a session of this repo (no API key, no external call) into
`scripts/prompt_summaries.json` (committed, prompt timestamp -> 1-3 English sentences); the script only renders
them. Before regenerating: `scripts/export_prompts.py --pending` lists finished turns lacking a summary; add them.
The newest turn (across all sessions) is marked in progress.
Sessions run in this directory but unrelated to the challenge go in `EXCLUDED_SESSIONS` in the script (session
id + reason): the repo is public, so never export unrelated work context. Check new sessions before exporting
