# #6 Benchmark script and streaming baseline

Type: AFK · US: 38–40, 42–44 (see [PRD](../prd.md))

## What to build

A benchmark script that runs the CLI as a subprocess, samples the summed RSS of the whole process tree, and records
wall time as the median of 3 warm runs after one warm-up, plus machine and version info (CLAUDE.md
"Benchmarking"). First committed log: the streaming strategy on the real dataset.

## Acceptance criteria

- [x] Peak memory is the summed RSS across all processes, sampled at ~50ms
- [x] Log records CPU, cores, RAM, OS, Python version, disk type, method and its limits
- [x] Streaming benchmark log committed

## Blocked by

- [#5](05-real-dataset-run-and-regression-test.md)
