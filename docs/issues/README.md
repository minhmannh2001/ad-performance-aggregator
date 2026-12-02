# Issues: Ad Performance Aggregator

Vertical slices of [prd.md](../prd.md), one file per issue. Every design detail lives in
[CLAUDE.md](../../CLAUDE.md); issues name decisions, not their details. "US n" = user story n in the PRD.
Each slice ships with its tests (full TDD) in commits that pass the whole suite (US 56 applies to every slice).

Parallelizable after #1: #2, #3, #5, #9.

| # | Slice | Type | Blocked by |
|---|---|---|---|
| [#1](01-tracer-bullet.md) | Tracer bullet: streaming CLI on clean CSV | HITL | — |
| [#2](02-null-ctr-and-cpa.md) | Null CTR and CPA | AFK | #1 |
| [#3](03-file-and-header-errors.md) | File and header errors | AFK | #1 |
| [#4](04-malformed-rows-and-strict-mode.md) | Malformed rows and strict mode | AFK | #3 |
| [#5](05-real-dataset-run-and-regression-test.md) | Real-dataset run and regression test | AFK | #1 |
| [#6](06-benchmark-script-and-streaming-baseline.md) | Benchmark script and streaming baseline | AFK | #5 |
| [#7](07-parallel-strategy-as-default.md) | Parallel strategy as default | AFK | #2, #4 |
| [#8](08-parallel-benchmark-and-worker-scaling.md) | Parallel benchmark and worker scaling | AFK | #6, #7 |
| [#9](09-stdlib-vs-polars-parsing-spike.md) | stdlib vs Polars parsing spike | HITL | #1 |
| [#10](10-polars-strategy.md) | Polars strategy | AFK | #7, #8, #9 |
| [#11](11-docker.md) | Docker | AFK | #10 |
| [#12](12-readme.md) | README | HITL | #11 |
| [#13](13-submission-wrap-up.md) | Submission wrap-up | HITL | #12 |
