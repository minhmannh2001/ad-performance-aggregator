# Issues: Ad Performance Aggregator

Vertical slices of [prd.md](prd.md). Every design detail lives in [CLAUDE.md](../CLAUDE.md); issues name decisions,
not their details. "US n" = user story n in the PRD. Each slice ships with its tests (full TDD) in commits that
pass the whole suite (US 56 applies to every slice).

Parallelizable after #1: #2, #3, #5, #9.

---

## #1 Tracer bullet: streaming CLI on clean CSV — HITL

### What to build

The thinnest end-to-end path: running the CLI with `--input` and `--output` on a clean CSV streams it once,
aggregates per campaign with exact arithmetic, ranks on exact CTR and CPA with the `campaign_id` tie-break, and
writes both top-10 files in the challenge's sample format with half-up rounding. A small hand-computed golden
fixture proves it byte for byte. Human checkpoint: the candidate reviews the hand-computed expected outputs,
because they are the oracle and must not be produced and checked by the same author.

### Acceptance criteria

- [ ] The spec's sample command shape runs with only the Python standard library
- [ ] Output directory is created if missing; existing files are overwritten
- [ ] Spend is summed as integer cents, counts as ints (see CLAUDE.md "Numeric contract")
- [ ] Ranking uses unrounded values; a fixture case where rounded values tie is ordered correctly
- [ ] Output column order and decimal places match the spec sample; half-up rounding proven at a boundary
- [ ] Fewer than 10 campaigns outputs all of them
- [ ] Golden fixture outputs match the hand-computed expected CSVs byte for byte; candidate approved them
- [ ] Test suite runs with one command; dev requirements listed

### Blocked by

None - can start immediately

US: 1–4, 8–14, 18, 47, 48

---

## #2 Null CTR and CPA — AFK

### What to build

Campaigns with zero total conversions get an empty CPA cell and are excluded from the lowest-CPA list;
campaigns with zero total impressions get an empty CTR cell and are excluded from the highest-CTR list.
A campaign missing one metric stays eligible for the other list.

### Acceptance criteria

- [ ] Zero-conversion campaign: empty CPA cell, absent from top CPA, present in top CTR when it qualifies
- [ ] Zero-impression campaign: empty CTR cell, absent from top CTR, present in top CPA when it qualifies
- [ ] No division-by-zero path reachable from any input

### Blocked by

- #1

US: 15–17

---

## #3 File and header errors — AFK

### What to build

The CLI handles input problems at the file and schema level: a missing or unreadable file and a header without a
required column stop the run with a one-line message and the data/IO exit code; columns are matched by name;
BOM and CRLF/LF are transparent; empty and header-only files produce header-only outputs. Exit codes follow
CLAUDE.md "CLI".

### Acceptance criteria

- [ ] Missing file and missing column: one stderr line, no traceback, exit code 1
- [ ] Bad arguments: exit code 2
- [ ] Reordered columns produce identical results
- [ ] BOM, CRLF and LF inputs produce identical results
- [ ] Empty and header-only files: both outputs contain only the header, exit code 0
- [ ] CLI behavior verified by running it as a subprocess

### Blocked by

- #1

US: 20–23, 26, 28

---

## #4 Malformed rows and strict mode — AFK

### What to build

Bad rows (per CLAUDE.md "Malformed-input policy") are skipped and counted, the first few reported on stderr with
line numbers, and the end-of-run summary lists rows processed, rows skipped, elapsed time and output paths.
`--strict` fails on the first bad row instead. Dates and logical constraints are deliberately not validated.

### Acceptance criteria

- [ ] Each bad-row category in the policy is skipped and counted (parametrized)
- [ ] Reported line numbers are correct, including with CRLF and BOM input
- [ ] Rows with an invalid date or clicks > impressions are NOT skipped
- [ ] `--strict` exits 1 on the first bad row with its line number
- [ ] Summary goes to stderr; stdout stays empty

### Blocked by

- #3

US: 5, 6, 24, 25

---

## #5 Real-dataset run and regression test — AFK

### What to build

Run the CLI on the real dataset fetched by the download script, commit the two result files, and add a regression
test that re-runs the real file and compares against the committed results, skipped when the dataset is absent.

### Acceptance criteria

- [ ] Result files for the real dataset committed
- [ ] Regression test passes with the dataset present and is skipped (not failed) without it
- [ ] Results inspected against an independent computation before committing

### Blocked by

- #1

US: 7, 51

---

## #6 Benchmark script and streaming baseline — AFK

### What to build

A benchmark script that runs the CLI as a subprocess, samples the summed RSS of the whole process tree, and records
wall time as the median of 3 warm runs after one warm-up, plus machine and version info (CLAUDE.md
"Benchmarking"). First committed log: the streaming strategy on the real dataset.

### Acceptance criteria

- [ ] Peak memory is the summed RSS across all processes, sampled at ~50ms
- [ ] Log records CPU, cores, RAM, OS, Python version, disk type, method and its limits
- [ ] Streaming benchmark log committed

### Blocked by

- #5

US: 38–40, 42–44

---

## #7 Parallel strategy as default — AFK

### What to build

Add `--strategy` and `--workers`, and a parallel strategy that splits the file into byte ranges by the ownership
rule in CLAUDE.md "`parallel` strategy", runs the shared stdlib pipeline per chunk, and merges. It becomes the
default. Skipped-row counts, reported line numbers and strict mode behave exactly like streaming.

### Acceptance criteria

- [ ] For a small fixture, every chunk count from 1 to rows+2 gives results identical to streaming
- [ ] Streaming and parallel agree on results and skip counts for all agreed fixtures (clean, malformed, CRLF, LF, BOM, no trailing newline, empty, header-only)
- [ ] Reported line numbers are global and match streaming
- [ ] `--strict` fails in parallel too
- [ ] Default strategy is parallel; real-dataset output equals the committed results
- [ ] Multiline-quoted-field limitation marked in code

### Blocked by

- #2, #4

US: 29–33, 49, 50

---

## #8 Parallel benchmark and worker scaling — AFK

### What to build

Benchmark the parallel strategy on the real dataset at 1, 2, 4, 8 and 10 workers with the benchmark script and
commit the log.

### Acceptance criteria

- [ ] Log shows time and summed peak RSS for every worker count
- [ ] Log committed alongside the streaming one

### Blocked by

- #6, #7

US: 39, 41, 43

---

## #9 stdlib vs Polars parsing spike — HITL

### What to build

A throwaway exploration (not committed as solution code) that feeds edge-case numeric inputs to both the stdlib
parser and Polars' native casts and shows how they differ. Human checkpoint: the candidate reviews the observed
differences before they are pinned.

### Acceptance criteria

- [ ] Covers at least leading/trailing spaces, leading `+`, underscores, non-ASCII digits, spend with >2 decimals
- [ ] Observed behavior per parser shown to and reviewed by the candidate

### Blocked by

- #1

US: 45

---

## #10 Polars strategy — AFK

### What to build

An optional Polars strategy selectable with `--strategy polars`, imported only when chosen, with an actionable
install message when missing. It uses exact decimal spend and the same output path. A characterization test pins
the differences observed in #9. Benchmark it and commit the log.

### Acceptance criteria

- [ ] Selecting Polars without it installed: one-line install hint, exit code 1
- [ ] Agrees with the stdlib strategies on all agreed fixtures and on the real dataset
- [ ] Characterization test pins the reviewed stdlib-vs-Polars differences
- [ ] Polars tests skipped (not failed) when Polars is absent
- [ ] Polars benchmark log committed

### Blocked by

- #7, #8, #9

US: 34, 35, 46, 52

---

## #11 Docker — AFK

### What to build

A container image that runs the default strategy with only the standard library, input mounted read-only and
results mounted, with a build context that excludes the dataset (CLAUDE.md "Docker").

### Acceptance criteria

- [ ] Image builds without sending the dataset in the build context
- [ ] Running the documented command on the real dataset reproduces the committed results
- [ ] Output files on the host are owned by the host user when using the documented flags

### Blocked by

- #10

US: 53

---

## #12 README — HITL

### What to build

The README covering everything the challenge requires plus the design write-up (structure in CLAUDE.md
"README"). Human checkpoint: the candidate reviews it.

### Acceptance criteria

- [ ] Setup, usage, exit codes, libraries used, processing time, peak memory
- [ ] Top-10 tables with a higher-precision CTR view explaining identical printed values
- [ ] Design decisions: streaming, rejected in-memory approach with estimate, parallel and its limitation, numeric contract, malformed-row policy including no date/logic validation
- [ ] Benchmarks: stage table, worker scaling, machine, method and limits, links to logs
- [ ] stdlib vs Polars parsing differences table
- [ ] Every command in the README runs verbatim
- [ ] Candidate approved

### Blocked by

- #11

US: 19, 27, 36, 37, 44, 54

---

## #13 Submission wrap-up — HITL

### What to build

Regenerate the prompts file by script, run the full test suite, and do the final pre-submission check against
the challenge's submission list.

### Acceptance criteria

- [ ] `PROMPTS.md` regenerated by script, not hand-edited
- [ ] Full test suite green with the dataset and Polars present
- [ ] Every item in the challenge's submission list present in the repository
- [ ] Candidate approved the final state

### Blocked by

- #12

US: 55, 56
