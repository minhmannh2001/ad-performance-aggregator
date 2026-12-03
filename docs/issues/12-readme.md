# #12 README

Type: HITL · US: 19, 27, 36, 37, 44, 54 (see [PRD](../prd.md))

## What to build

The README covering everything the challenge requires plus the design write-up (structure in CLAUDE.md
"README"). Human checkpoint: the candidate reviews it.

## Acceptance criteria

- [x] Setup, usage, exit codes, libraries used, processing time, peak memory
- [x] Top-10 tables with a higher-precision CTR view explaining identical printed values
- [x] Design decisions: streaming, rejected in-memory approach with estimate, parallel and its limitation, numeric contract, malformed-row policy including no date/logic validation
- [x] Benchmarks: stage table, worker scaling, machine, method and limits, links to logs
- [x] Explain the `parallel` run-to-run variance on P/E-core Apple silicon with the observed range (see CLAUDE.md "Open questions")
- [x] stdlib vs Polars parsing differences table
- [x] Every command in the README runs verbatim
- [x] Candidate approved

## Blocked by

- [#11](11-docker.md)
