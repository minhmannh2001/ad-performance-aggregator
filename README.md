# Ad Performance Aggregator

A Python CLI that aggregates the ~1GB ad-performance CSV from the
[FV-SEC001 challenge](docs/challenge.md) by `campaign_id` and writes the top 10 campaigns by CTR and by CPA.

- **Default run:** 4.4 s and 247 MB peak RAM on the 1GB file (Apple M4, 10 workers, standard library only).
- **Lowest-memory run:** `--strategy streaming` takes 27 s with a constant 19 MB.
- **Outputs:** [`results/top10_ctr.csv`](results/top10_ctr.csv) and [`results/top10_cpa.csv`](results/top10_cpa.csv)
  come from the real dataset.

## Results

The dataset holds 26,843,544 rows for only 50 campaigns, and every campaign has a CTR of about 0.0275. The
spec's 4-decimal CTR therefore prints `0.0275` for nearly all of them. The ranking uses the exact values, shown
here with 8 decimals so the order is visible (this column is not part of the CSV).

**Top 10 by CTR** ([`results/top10_ctr.csv`](results/top10_ctr.csv))

| campaign_id | total_impressions | total_clicks | total_spend | total_conversions | CTR | CPA | CTR (8 dp) |
|---|---|---|---|---|---|---|---|
| CMP005 | 13648608306 | 375627610 | 394780333.96 | 20403485 | 0.0275 | 19.35 | 0.02752131 |
| CMP022 | 13703365735 | 377109904 | 395899684.64 | 20480486 | 0.0275 | 19.33 | 0.02751951 |
| CMP023 | 13657508417 | 375769033 | 394203576.87 | 20390213 | 0.0275 | 19.33 | 0.02751373 |
| CMP011 | 13714973625 | 377330481 | 396309000.78 | 20463005 | 0.0275 | 19.37 | 0.02751230 |
| CMP018 | 13708338704 | 377076026 | 396003175.53 | 20477639 | 0.0275 | 19.34 | 0.02750705 |
| CMP026 | 13652760288 | 375491308 | 394442607.58 | 20370126 | 0.0275 | 19.36 | 0.02750296 |
| CMP019 | 13675562649 | 376096719 | 395062881.56 | 20415450 | 0.0275 | 19.35 | 0.02750137 |
| CMP042 | 13717935895 | 377260350 | 396576467.39 | 20507021 | 0.0275 | 19.34 | 0.02750125 |
| CMP004 | 13705584584 | 376906722 | 395992597.40 | 20491770 | 0.0275 | 19.32 | 0.02750023 |
| CMP027 | 13719269461 | 377233894 | 396153928.92 | 20462054 | 0.0275 | 19.36 | 0.02749665 |

**Top 10 by lowest CPA** ([`results/top10_cpa.csv`](results/top10_cpa.csv))

| campaign_id | total_impressions | total_clicks | total_spend | total_conversions | CTR | CPA | CPA (4 dp) |
|---|---|---|---|---|---|---|---|
| CMP016 | 13686317849 | 375883156 | 393677129.86 | 20410131 | 0.0275 | 19.29 | 19.2883 |
| CMP049 | 13678441909 | 375790166 | 393822976.90 | 20408613 | 0.0275 | 19.30 | 19.2969 |
| CMP032 | 13707961325 | 376277379 | 395003523.04 | 20469062 | 0.0274 | 19.30 | 19.2976 |
| CMP034 | 13663387190 | 375490759 | 394029600.32 | 20403716 | 0.0275 | 19.31 | 19.3117 |
| CMP040 | 13707493063 | 376364561 | 395064372.66 | 20444877 | 0.0275 | 19.32 | 19.3234 |
| CMP004 | 13705584584 | 376906722 | 395992597.40 | 20491770 | 0.0275 | 19.32 | 19.3245 |
| CMP047 | 13704337167 | 376533784 | 395185526.77 | 20447393 | 0.0275 | 19.33 | 19.3269 |
| CMP045 | 13689842314 | 376256850 | 394756303.73 | 20424317 | 0.0275 | 19.33 | 19.3278 |
| CMP022 | 13703365735 | 377109904 | 395899684.64 | 20480486 | 0.0275 | 19.33 | 19.3306 |
| CMP024 | 13665607452 | 375614418 | 394482754.56 | 20406008 | 0.0275 | 19.33 | 19.3317 |

## Quick start

Requires Python 3.11+. The solution itself uses only the standard library.

```bash
git clone https://github.com/minhmannh2001/ad-performance-aggregator.git
cd ad-performance-aggregator
scripts/fetch_data.sh                      # downloads ~363MB, verifies SHA-256, unzips to data/ad_data.csv
python aggregator.py --input data/ad_data.csv --output results/
```

The challenge's sample command `python aggregator.py --input ad_data.csv --output results/` also works as-is
when `ad_data.csv` is in the current directory.

Development tools (tests, the Polars strategy, the benchmark script):

```bash
pip install -r requirements-dev.txt        # pytest, polars, psutil
```

## Usage

```
python aggregator.py --input FILE [--output DIR] [--strategy parallel|streaming|polars] [--workers N] [--strict] [--progress]
```

| Option | Meaning |
|---|---|
| `--input` | CSV file with the challenge schema (columns are matched by name, a UTF-8 BOM is accepted) |
| `--output` | Directory for `top10_ctr.csv` and `top10_cpa.csv`; default `results/` in the repository root. Created if missing, existing files are overwritten |
| `--strategy` | `parallel` (default), `streaming` or `polars`; see [Strategies](#strategies) |
| `--workers` | Processes for `parallel`; default `os.cpu_count()` |
| `--strict` | Stop at the first malformed row instead of skipping it |
| `--progress` | Show the share of the input processed, redrawn on one stderr line (`streaming` and `parallel`; Polars runs as one query and has no progress to report) |

Everything else goes to stderr. Progress is off by default so logs and redirected output stay clean (each
update redraws the line with `\r`); the first line says so:

```
aggregating data/ad_data.csv (parallel, 10 workers); progress is off to keep logs clean, add --progress to show it
processed 26843544 rows, skipped 0, in 4.91s (parallel, 10 workers)
wrote results/top10_ctr.csv, results/top10_cpa.csv
```

| Exit code | When |
|---|---|
| 0 | Success, including when malformed rows were skipped |
| 1 | Data or file error: missing input, missing required column, unreadable file, `--strict` hit a bad row, `--strategy polars` without Polars installed. One-line `error: ...` message, no traceback |
| 2 | Invalid arguments (argparse) |

### Output format

- Columns match the spec. `total_spend` uses 2 decimals, `CTR` 4 and `CPA` 2, rounded half up.
- Ties are broken by `campaign_id` ascending.
- **CPA null:** when a campaign's total conversions are 0, its CPA is an empty cell. Such a campaign is left out
  of the CPA list but can still appear in the CTR list.
- **CTR null:** total impressions of 0 are treated the same way, giving an empty CTR cell.
- **Short lists:** with fewer than 10 eligible campaigns, a list has fewer rows. An empty or header-only input
  produces both files with only the header.

## Design decisions

### Strategies

All strategies produce byte-identical output on the real dataset and on the shared test fixtures.

| Strategy | How it works | Why it exists |
|---|---|---|
| `streaming` | `csv.reader` over the open file, one row at a time, into a dict of per-campaign totals | Constant memory whatever the file size; the simplest correct baseline |
| `parallel` (default) | Splits the file into one byte range per worker. Each worker runs the same reader and aggregation code as `streaming` on its range, and the main process merges the partial totals in file order | Uses all cores while memory stays bounded |
| `polars` | Polars lazy `scan_csv` and `group_by` on the streaming engine | Library reference for the benchmarks. Optional: imported only when selected |

Strategies are plain functions in a dict (`ad_aggregator/strategies.py`); the pure logic (parsing, validation,
aggregation, ranking, formatting) lives in `ad_aggregator/core.py`.

**The default is `parallel`, not `polars`,** even though Polars is faster:

- It runs right after `git clone` with no installation.
- Picking a strategy depending on whether Polars happens to be installed would make behavior
  environment-dependent and harder to debug.

### Why there is no in-memory strategy

Reading the whole file into Python objects is the usual brute-force approach, and I deliberately did not
implement it:

- **Raw rows:** one row as a list of 6 strings takes about 430 bytes (`sys.getsizeof`). 26.8M rows therefore need
  about **11–12 GB**.
- **Parsed tuples:** even parsed into compact tuples (about 190 bytes each), rows need roughly 5 GB, against a
  1 GB file.
- **No benefit:** the aggregation is a single pass with 50 keys, so holding every row brings nothing.

Streaming does the same work in 19 MB.

### How `parallel` splits the file

- **Byte ranges:** the data part of the file (after the header) is split into N equal byte ranges. A range owns
  every line whose first byte falls inside it.
- **Range boundaries:** a worker seeks to its start and drops the partial line it lands in, unless the start
  directly follows a newline. It keeps reading until a line starts past its end. Every line is therefore read
  exactly once.
- **Verification:** a test checks this by splitting a small file for every N from 1 to rows + 2 and comparing
  the result with `streaming`.
- **Line numbers:** workers report local line numbers, and the main process converts them to global ones. Skip
  reports and `--strict` errors are therefore identical to `streaming`. Results are consumed in file order, so
  `--strict` reports the earliest bad row in the file.
- **Known limit:** a quoted field containing a newline would be split across ranges. The schema has no
  free-text fields, so this does not occur in the dataset; use `--strategy streaming` for such input.

### Numeric contract

- **No floats in sums:**
  - Counts are Python `int`. Per-campaign impressions reach 1.37e10, which needs 64-bit integers.
  - `spend` is parsed into integer cents and summed exactly. Polars uses `Decimal(20, 2)` for the same reason.
- **Exact ranking:** CTR and CPA are computed as exact fractions, and ranking uses those unrounded values.
  This is essential here: rounded CTRs are nearly all `0.0275` (see [Results](#results)).
- **Rounding:** output is rounded half up, matching the spec's sample format. Python's `round()` rounds half to
  even (`round(0.125, 2)` gives `0.12`; half up gives `0.13`), and binary floats make it worse
  (`round(2.675, 2)` gives `2.67`). Rounding is done with exact integer arithmetic instead.

### Malformed input

The dataset is clean, but the solution may run on other files, so bad input is handled explicitly.

**Header:**
- Columns are mapped by name, and a UTF-8 BOM is stripped.
- A missing required column fails fast (exit 1).

**What counts as a bad row:**
- wrong number of fields
- empty `campaign_id`
- empty, non-numeric or negative number
- `spend` with more than 2 decimals

**Handling:** each bad row is skipped and counted, and the first 5 are printed with their line numbers.
`--strict` turns the first one into an error.

**Not validated, on purpose:**
- `date`: it takes no part in any metric, so rejecting rows over it would drop valid numbers.
- Business rules such as clicks ≤ impressions or conversions ≤ clicks: the spec never states them, and
  inventing them could discard legitimate data.

### Parsing differences: standard library vs Polars

Each side keeps its native parser for **syntax**. The **policy** (no negatives, at most 2 decimals in `spend`) is
enforced identically by both. Raw Polars casts would accept `-3` and round `5.555` to `5.56`, so the Polars
strategy checks these explicitly.

These cases are pinned by `test_parsing_differences_between_stdlib_and_polars` in
[`tests/test_polars.py`](tests/test_polars.py):

| Field value | stdlib (`streaming`, `parallel`) | `polars` |
|---|---|---|
| `" 12"`, `"12 "` (surrounding spaces) | accepted | rejected |
| `"1_000"`, `"1_000.00"` (underscore separators) | accepted | rejected |
| `"١٢"`, `"１２"`, `"１.５"` (non-ASCII digits) | accepted | rejected |
| spend `" 5.50"`, `"5.50 "` | accepted | rejected |
| spend `"5."`, `".5"`, `"1e2"` | rejected | accepted |
| `"-3"`, spend `"-0.50"`, spend `"5.555"` | rejected | rejected |

Two more differences:
- **Skip reasons:** Polars reports skipped rows with the same line numbers but a generic reason ("rejected by
  Polars parsing").
- **Extra fields:** a row with more fields than the header makes the whole Polars run fail with a hint to use
  `--strategy streaming`; the stdlib strategies skip that row instead.

## Benchmarks

`scripts/benchmark.py` runs the CLI as a subprocess and reports wall time and peak RSS summed over the whole
process tree. Each case gets one warm-up run, then the median of the measured runs is taken.

Machine: Apple M4 (4 performance + 6 efficiency cores), 16 GB RAM, SSD, macOS 26.3, Python 3.11.9, Polars 1.42.1.

**Strategies** ([log](benchmarks/2026-12-03-polars.md), 3 runs each)

| Strategy | Median time | Peak RSS |
|---|---|---|
| `polars` | 0.84 s | 1,330 MB |
| `parallel` (10 workers) | 4.36 s | 247 MB |
| `streaming` | 27.12 s | 19 MB |

- **Polars** is about 5× faster than `parallel`, at about 5× the memory.
- **`streaming`** trades time for the smallest footprint.
- **Development history:** the stages were benchmarked as they were built:
  [streaming](benchmarks/2026-12-03-streaming.md), then
  [parallel worker scaling](benchmarks/2026-12-03-parallel.md), then the three-strategy comparison above.

**`parallel` worker scaling** ([log](benchmarks/2026-12-03-parallel.md), 5 runs each)

| Workers | Median time | Min–max | Peak RSS |
|---|---|---|---|
| 1 | 27.03 s | 26.88–27.12 s | 57 MB |
| 2 | 39.15 s | 15.92–66.71 s | 78 MB |
| 4 | 15.64 s | 14.74–17.05 s | 120 MB |
| 8 | 9.83 s | 9.73–10.03 s | 205 MB |
| 10 | 10.33 s | 10.22–10.53 s | 248 MB |

**Run-to-run variance of `parallel` on this machine.**

The figures are inconsistent between runs:
- The same configuration swings widely: 10 workers took 4.4 s in the strategy comparison but about 10 s in the
  scaling run, and 2 workers ranged from 16 s to 67 s within one case.
- `streaming` stays stable at 26.6–28.5 s.

Causes ruled out:
- background apps (closed before measuring)
- thermal throttling (no warnings, unchanged single-core speed)
- uneven chunks (splitting into 8× more chunks gave no gain)

The remaining hypothesis, **not proven**, is that macOS places worker processes on performance or efficiency
cores differently from run to run. Efficiency cores are several times slower for this workload.

The honest summary for this machine is therefore **4–10 s with 10 workers**. Verifying the hypothesis would take
`powermetrics` sampling or a run on a homogeneous-core Linux machine.

**Method and limits:**
- **Memory sampling:** RSS is sampled every 50 ms, so shorter spikes can be missed. Summing RSS across processes
  double-counts shared pages, so multi-process figures are an upper bound.
- **Why not `ru_maxrss` or `/usr/bin/time -l`:** they report the largest single child, not the concurrent total.
- **Cache:** warm page cache only; cold-cache runs would need `sudo purge`.
- **Recorded context:** every log records the commit, machine, versions, and load average and swap before
  measuring.

To reproduce a measurement:

```bash
scripts/benchmark.py --input data/ad_data.csv --label strategies -- "--strategy polars" "--strategy parallel" "--strategy streaming"
```

## Testing

```bash
pytest                    # fast suite (~7 s): core logic, strategies, CLI, Polars, benchmark script
pytest -m real_data       # full 1GB dataset: every strategy must reproduce the committed results/
pytest -m docker          # builds and runs the Docker image (needs a running Docker daemon)
```

What the fast suite covers:
- **Core logic:**
  - row parsing
  - half-up rounding at boundaries vs `round()`
  - null CTR/CPA rendering and exclusion
  - tie-breaks, fewer than 10 campaigns
  - ranking by exact values when rounded values tie
- **Golden test:** a small hand-computed fixture compared byte for byte.
- **Cross-strategy equality** on clean, malformed, CRLF, LF, BOM, no-trailing-newline, empty and header-only
  inputs.
- **`parallel` splitting:** every split count from 1 to rows + 2 matches `streaming`.
- **`--strict`:** same line numbers in all strategies.
- **CLI:** exit codes and error messages.
- **Polars:** these tests are skipped, not failed, when Polars is not installed.

The `real_data` and `docker` tests are deselected by default to keep the development loop fast.

The code was developed test-first, issue by issue ([docs/issues](docs/issues)).

## Docker

The image contains only `aggregator.py` and `ad_aggregator/` on `python:3.11-slim`, with no extra packages.

```bash
docker build -t ad-aggregator .
docker run --rm --user "$(id -u):$(id -g)" \
  -v "$PWD/data:/data:ro" -v "$PWD/results:/results" \
  ad-aggregator --input /data/ad_data.csv --output /results
```

- **Ownership:** `--user` makes the result files belong to you instead of root.
- **Build context:** `.dockerignore` keeps the 1GB `data/` directory out of it.
- **CPU limits:** `os.cpu_count()` inside a container ignores `--cpus` limits, so pass `--workers` explicitly
  when you limit CPUs (e.g. `--cpus 2 ... --workers 2`).
- **Polars:** not in the image, so `--strategy polars` exits with an install hint.
- **Timings:** on macOS Docker runs inside a VM, so the benchmarks above are native runs only.

## Libraries

| Library | Used for | Needed to run the solution |
|---|---|---|
| Python standard library (`csv`, `multiprocessing`, `fractions`, `argparse`) | everything in `streaming` and `parallel` | yes |
| [Polars](https://pola.rs) 1.42.1 | optional `--strategy polars` (benchmark reference) | no |
| pytest 9.0.3 | tests | no |
| psutil 7.2.2 | process-tree memory sampling in `scripts/benchmark.py` | no |

## Known limitations

- **Quoted newlines:** quoted fields containing newlines are not supported by `parallel`; use `--strategy
  streaming`.
- **Extra fields in Polars:** with `--strategy polars`, a row with more fields than the header fails the run
  instead of being skipped.
- **Benchmark coverage:** benchmarks come from one laptop with heterogeneous cores, and `parallel` timings vary
  between runs there (see above). No cold-cache or Linux numbers.
- **Writes are not atomic:** if a run is interrupted, rerun it.

## AI usage

This solution was built with Claude Code:
- design interview
- PRD and issue breakdown
- test-first implementation
- benchmarks
- this README

Every design decision was reviewed and chosen by me, and is recorded in [CLAUDE.md](CLAUDE.md), with the PRD in
[docs/prd.md](docs/prd.md). The raw prompts are in [PROMPTS.md](PROMPTS.md), each followed by a short summary of the assistant's
reply (written by Claude Code from the transcript) so the session can be followed without the full transcript.

### Skills used

Claude Code skills are reusable instruction sets invoked with a slash command. The workflow went from design to
plan to implementation:

| Skill | What it does | How it was used here | Output in this repo |
|---|---|---|---|
| `/grill-me` | Interviews the user one question at a time until every branch of the design is resolved | 13 questions: language, strategies, numeric contract, malformed-row policy, CLI, `parallel` design, layout, benchmarking, tests, Docker, stage plan | The decisions in [CLAUDE.md](CLAUDE.md) |
| `/to-prd` | Turns the conversation into a product requirements document | Wrote 56 user stories that point to CLAUDE.md instead of copying it | [docs/prd.md](docs/prd.md) |
| `/to-issues` | Splits a plan into independently doable vertical slices ("tracer bullets") with dependencies | 13 slices, each runnable end to end (CLI to output to test), marked AFK or human-in-the-loop | [docs/issues/](docs/issues) |
| `/tdd` | Red-green-refactor: one failing test, the minimum code to pass it, repeat; plan approved before coding | Invoked for issues #1 to #12 and used for every code change. #8 (benchmark run), #9 (throwaway spike) and #12 (README) had no code to test-drive. Tests that passed on first run were checked with deliberate mutations | `tests/`, one commit per green step |

Two plugins were also active during development, loaded automatically at session start rather than invoked:
- **ponytail:** pushes for the simplest working code: stdlib first, no speculative abstractions, and deliberate
  shortcuts marked with a `ponytail:` comment naming their limit (e.g. the quoted-newline limit in
  `ad_aggregator/strategies.py`).
- **caveman:** makes the assistant's chat replies terse. It affects only the conversation, not the code or the docs.
