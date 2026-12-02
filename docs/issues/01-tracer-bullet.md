# #1 Tracer bullet: streaming CLI on clean CSV

Type: HITL · US: 1–4, 8–14, 18, 47, 48 (see [PRD](../prd.md))

## What to build

The thinnest end-to-end path: running the CLI with `--input` and `--output` on a clean CSV streams it once,
aggregates per campaign with exact arithmetic, ranks on exact CTR and CPA with the `campaign_id` tie-break, and
writes both top-10 files in the challenge's sample format with half-up rounding. A small hand-computed golden
fixture proves it byte for byte. Human checkpoint: the candidate reviews the hand-computed expected outputs,
because they are the oracle and must not be produced and checked by the same author.

## Acceptance criteria

- [x] The spec's sample command shape runs with only the Python standard library
- [x] Output directory is created if missing; existing files are overwritten
- [x] Spend is summed as integer cents, counts as ints (see [CLAUDE.md](../../CLAUDE.md) "Numeric contract")
- [x] Ranking uses unrounded values; a fixture case where rounded values tie is ordered correctly
- [x] Output column order and decimal places match the spec sample; half-up rounding proven at a boundary
- [x] Fewer than 10 campaigns outputs all of them
- [x] Golden fixture outputs match the hand-computed expected CSVs byte for byte; candidate approved them
- [x] Test suite runs with one command; dev requirements listed

## Blocked by

None - can start immediately
