# #7 Parallel strategy as default

Type: AFK · US: 29–33, 49, 50 (see [PRD](../prd.md))

## What to build

Add `--strategy` and `--workers`, and a parallel strategy that splits the file into byte ranges by the ownership
rule in [CLAUDE.md](../../CLAUDE.md) "`parallel` strategy", runs the shared stdlib pipeline per chunk, and merges. It becomes the
default. Skipped-row counts, reported line numbers and strict mode behave exactly like streaming.

## Acceptance criteria

- [x] For a small fixture, every chunk count from 1 to rows+2 gives results identical to streaming
- [x] Streaming and parallel agree on results and skip counts for all agreed fixtures (clean, malformed, CRLF, LF, BOM, no trailing newline, empty, header-only)
- [x] Reported line numbers are global and match streaming
- [x] `--strict` fails in parallel too
- [x] Default strategy is parallel; real-dataset output equals the committed results
- [x] Multiline-quoted-field limitation marked in code

## Blocked by

- [#2](02-null-ctr-and-cpa.md), [#4](04-malformed-rows-and-strict-mode.md)
