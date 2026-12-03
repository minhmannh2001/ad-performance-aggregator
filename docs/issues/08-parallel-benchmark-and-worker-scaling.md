# #8 Parallel benchmark and worker scaling

Type: AFK · US: 39, 41, 43 (see [PRD](../prd.md))

## What to build

Benchmark the parallel strategy on the real dataset at 1, 2, 4, 8 and 10 workers with the benchmark script and
commit the log.

## Acceptance criteria

- [x] Log shows time and summed peak RSS for every worker count
- [x] Log committed alongside the streaming one

## Blocked by

- [#6](06-benchmark-script-and-streaming-baseline.md), [#7](07-parallel-strategy-as-default.md)
