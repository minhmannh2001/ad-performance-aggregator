# PRD: Ad Performance Aggregator CLI

Source of truth for requirements: [challenge.md](challenge.md). Source of truth for every design decision, measured
dataset fact and number referenced below: [CLAUDE.md](../CLAUDE.md). This PRD names decisions; it does not repeat
their details. If the two disagree, CLAUDE.md wins and this file is updated.

## Problem Statement

A reviewer of the FV-SEC001 challenge has a ~1GB ad-performance CSV and needs per-campaign analytics: the 10
campaigns with the highest CTR and the 10 with the lowest CPA. The answer must be exactly right, computed with
bounded memory and good speed, from code that is clean, tested, and whose non-obvious choices are explained.
The dataset hides traps: metrics that differ only in far decimal places, so ranking on rounded values silently
gives the wrong order; CRLF line endings; totals beyond 32-bit range; and the possibility that the tool is later
run on other, dirtier files.

## Solution

A Python command-line tool that streams the CSV, aggregates by `campaign_id` with exact arithmetic, and writes
`top10_ctr.csv` and `top10_cpa.csv` in the challenge's sample format. It offers three interchangeable processing
strategies (single-process streaming, multi-process parallel as the default, and an optional Polars-based one for
comparison), a documented policy for malformed input, a test suite built test-first, and benchmark logs showing
time and peak memory for every strategy. The README explains the design, the trade-offs, and the measured results.

## User Stories

### Running the tool

1. As a reviewer, I want to run the tool with the exact sample command from the challenge (`--input`, `--output`), so that I need no extra instructions to try it.
2. As a reviewer, I want the tool to run right after cloning with only a Python interpreter, so that I don't install anything to see the default result.
3. As a reviewer, I want the output directory created automatically if it doesn't exist, so that a fresh clone works without manual setup.
4. As a reviewer, I want existing output files overwritten, so that reruns always reflect the latest run.
5. As a reviewer, I want a short summary on stderr (rows processed, rows skipped, elapsed time, output paths), so that I know what happened without opening files.
6. As a reviewer, I want stdout to stay clean, so that the tool composes with other shell commands.
7. As a reviewer, I want to download and verify the dataset with one script, so that I reproduce the exact input the results came from.

### Correct results

8. As a reviewer, I want impressions, clicks, spend and conversions summed per campaign over every row, including repeated (campaign, date) pairs, so that totals are complete.
9. As a reviewer, I want spend summed exactly rather than with floating-point accumulation, so that totals are correct by construction, not by luck.
10. As a reviewer, I want CTR and CPA computed from the totals, so that they follow the challenge's definitions.
11. As a reviewer, I want campaigns ranked on exact, unrounded CTR and CPA, so that campaigns whose rounded values print identically are still ordered correctly.
12. As a reviewer, I want ties broken by `campaign_id` ascending, so that output is deterministic across runs and strategies.
13. As a reviewer, I want output formatted exactly like the challenge sample (column order, decimal places), so that the files match expected values precisely.
14. As a reviewer, I want half-up rounding at the output boundary, so that printed values follow the conventional rule rather than banker's rounding.
15. As a reviewer, I want campaigns with zero total conversions to get an empty CPA cell and be excluded from the lowest-CPA list, so that division by zero never produces a misleading value.
16. As a reviewer, I want campaigns with zero total impressions to get an empty CTR cell and be excluded from the highest-CTR list, so that the same rule holds symmetrically for CTR.
17. As a reviewer, I want a campaign with null CPA to remain eligible for the CTR list (and vice versa), so that one missing metric doesn't hide the other.
18. As a reviewer, I want fewer than 10 rows output when fewer than 10 campaigns qualify, so that the tool never invents rows.
19. As a reviewer, I want the README to show the top-10 CTR values at higher precision, so that I can see why rows printing the same CTR are in the order shown.

### Malformed and unusual input

20. As a reviewer, I want a missing or unreadable input file reported in one line with a non-zero exit code and no traceback, so that errors are clear.
21. As a reviewer, I want a header missing a required column to stop the run immediately, so that results are never computed on the wrong schema.
22. As a reviewer, I want columns matched by name rather than position, so that a file with reordered columns still works.
23. As a reviewer, I want a UTF-8 BOM and CRLF or LF line endings handled transparently, so that files from different tools work.
24. As a reviewer, I want malformed rows skipped, counted, and the first few reported with line numbers, so that one bad line doesn't kill a 1GB job and nothing is dropped silently.
25. As a reviewer, I want a strict mode that fails on the first malformed row, so that I can choose to reject dirty input.
26. As a reviewer, I want an empty or header-only file to produce header-only outputs and a success exit code, so that edge-case inputs behave predictably.
27. As a reviewer, I want the README to explain why dates and logical constraints (such as clicks greater than impressions) are not validated, so that I understand the policy is deliberate.
28. As a reviewer, I want distinct exit codes for success, data or IO errors, and bad arguments, so that the tool can be scripted.

### Strategies and performance

29. As a reviewer, I want to choose a processing strategy from the command line, so that I can compare approaches on the same input.
30. As a reviewer, I want the default strategy to be the fastest standard-library one, fixed rather than environment-dependent, so that behavior is predictable.
31. As a reviewer, I want a single-process streaming strategy with memory independent of file size, so that I can see the baseline memory-efficient approach.
32. As a reviewer, I want a parallel strategy that uses all cores and lets me set the worker count, so that large files process in a few seconds.
33. As a reviewer, I want the parallel strategy to report the same skipped rows and line numbers as streaming, so that strategy choice never changes diagnostics.
34. As a reviewer, I want an optional Polars strategy, so that I can compare hand-written stdlib code against a columnar library.
35. As a reviewer, I want a clear message telling me how to install Polars if I pick that strategy without it, so that the failure is actionable.
36. As a reviewer, I want the README to explain why reading the whole file into memory was rejected, with an estimate, so that I see the reasoning behind streaming.
37. As a reviewer, I want the parallel strategy's known limitation (quoted fields containing newlines) documented with the workaround, so that I know when to use streaming instead.

### Benchmarks

38. As a reviewer, I want processing time for the 1GB file for every strategy, so that the README answers the challenge's required question.
39. As a reviewer, I want peak memory measured across all processes, not just the main one, so that parallel memory isn't under-reported.
40. As a reviewer, I want each figure to be a median of several warm runs, so that numbers are stable.
41. As a reviewer, I want parallel timings at several worker counts, so that I can see how it scales.
42. As a reviewer, I want the machine, OS and library versions recorded with every benchmark, so that I can interpret the numbers.
43. As a reviewer, I want benchmark logs committed per stage, so that I can follow how performance evolved.
44. As a reviewer, I want the measurement method and its limits stated, so that I can judge how far to trust the numbers.

### Parsing differences

45. As a reviewer, I want to see how the stdlib and Polars parsers differ on edge-case numeric inputs, so that I understand when the strategies might disagree.
46. As a reviewer, I want those differences pinned by a test, so that a change in a library's behavior is caught.

### Quality, tests and packaging

47. As a reviewer, I want a test suite that runs with one command, so that I can verify correctness myself.
48. As a reviewer, I want a small hand-computed fixture whose expected outputs are compared byte for byte, so that correctness is checked against an independent oracle.
49. As a reviewer, I want all strategies proven to agree on the same inputs, so that the faster strategies are trusted as much as the simple one.
50. As a reviewer, I want parallel chunk boundaries tested for every split of a small file, so that no row is lost or double-counted.
51. As a reviewer, I want a regression test that re-runs the real file against the committed results when the dataset is present, so that the submitted outputs are reproducible.
52. As a reviewer, I want tests that need Polars or the dataset skipped (not failed) when those are absent, so that the suite runs in a minimal environment.
53. As a reviewer, I want a Dockerfile that runs the default strategy with the data mounted read-only, so that I can run it without a local Python setup.
54. As a reviewer, I want the README to list setup, usage, libraries used, timing, peak memory and design decisions, so that every item the challenge asks for is in one place.
55. As a reviewer, I want a `PROMPTS.md` with the raw prompts used, so that I can assess how the candidate works with AI tools.
56. As a reviewer, I want each commit to pass the tests and say what changed and why, so that the history is readable.

## Implementation Decisions

All details live in [CLAUDE.md](../CLAUDE.md) under "Decisions made". Summary of what is decided, by area:

- **Modules** (agreed during design review):
  - *Core*: pure, no I/O beyond writing results. Turns raw CSV rows into validated records, accumulates per-campaign totals, merges partial totals, computes metrics, ranks, formats, writes the two CSVs. Deep module: small interface ("rows in, totals out"; "totals in, files out"), most of the logic, tested in isolation.
  - *Strategies*: one function per strategy, all feeding rows into the same core; selected through a plain name-to-function mapping, not a class hierarchy. Streaming and parallel share the stdlib parser; Polars uses its own native parsing.
  - *CLI entry point*: argument parsing, strategy selection, exit codes, stderr summary.
  - *Benchmark script*: runs the CLI as a subprocess and samples the whole process tree.
- **Numeric contract**: exact integer arithmetic, rank on exact values, half-up rounding only at output, empty cells for null metrics. See CLAUDE.md "Numeric contract".
- **Malformed-input policy**: fail fast on schema, skip and report bad rows, strict mode, no date or logical-constraint validation. See CLAUDE.md "Malformed-input policy".
- **Parsing**: stdlib and Polars keep their native parsers; differences are observed, then pinned and documented. See CLAUDE.md "Parsing".
- **CLI contract**: flags, default strategy, exit codes, output behavior. See CLAUDE.md "CLI".
- **Parallel strategy**: byte-range chunk ownership rule, one chunk per worker, global line numbers, strict-mode semantics, known limitation. See CLAUDE.md "`parallel` strategy".
- **Runtime**: Python 3.11+, zero runtime dependencies; Polars, pytest and psutil are dev-only. See CLAUDE.md "Layout".
- **Delivery order**: eight stages, each with a verification gate. See CLAUDE.md "Stage plan".

## Testing Decisions

- **Good test** = checks externally visible behavior (output files, totals, ranks, skip counts, exit codes, messages), never internal structure. Strategies are interchangeable behind one contract, so the same assertions run against all of them.
- **Workflow**: full TDD, red-green-refactor, for every module including CLI and Polars. The only exception by nature is the stdlib-vs-Polars divergence test, written after an exploratory spike as a characterization test.
- **Modules tested**: core (unit and golden fixture), strategies (cross-strategy equality, chunk boundaries, strict mode, divergence), CLI (subprocess-level), plus a real-data regression test. Detailed list in CLAUDE.md "Tests".
- **Oracle**: a small hand-computed fixture with expected outputs, independent of the code under test.
- **Prior art**: none. The repository has no tests yet; this suite establishes the conventions (pytest, parametrized cases, skip when optional dependencies or the dataset are missing).

## Out of Scope

- An in-memory (read-whole-file) strategy: rejected and explained in the README only.
- Libraries other than Polars (DuckDB, pandas).
- Validating dates or business rules not stated in the challenge.
- Handling quoted fields containing newlines in the parallel strategy.
- Packaging (pyproject, publishing), linting and type-checking tools, pre-commit hooks, CI.
- Cold-cache benchmarks and benchmarks inside Docker.
- Atomic output writes, progress bars, automatic strategy selection.
- Running tests or Polars inside the Docker image.

## Further Notes

- The dataset is never committed. Reviewers fetch it with the download script, which verifies its checksum.
- `PROMPTS.md` is regenerated by script before each submission commit and never hand-edited.
- Docker is built last, after the solution runs locally.
