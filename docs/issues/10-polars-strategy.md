# #10 Polars strategy

Type: AFK · US: 34, 35, 46, 52 (see [PRD](../prd.md))

## What to build

An optional Polars strategy selectable with `--strategy polars`, imported only when chosen, with an actionable
install message when missing. It uses exact decimal spend and the same output path. A characterization test pins
the differences observed in #9. Benchmark it and commit the log.

## Acceptance criteria

- [x] stdlib `parse_cents` accepts surrounding whitespace on both sides (fixes `" 5.50"` ok / `"5.50 "` rejected)
- [x] Polars enforces the malformed-row policy itself: negatives and spend with >2 decimals are skipped, not cast
- [x] Selecting Polars without it installed: one-line install hint, exit code 1
- [x] Agrees with the stdlib strategies on all agreed fixtures and on the real dataset
- [x] Characterization test pins the reviewed stdlib-vs-Polars differences
- [x] Polars tests skipped (not failed) when Polars is absent
- [ ] Polars benchmark log committed

## Blocked by

- [#7](07-parallel-strategy-as-default.md), [#8](08-parallel-benchmark-and-worker-scaling.md), [#9](09-stdlib-vs-polars-parsing-spike.md)
