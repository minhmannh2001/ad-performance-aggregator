# #5 Real-dataset run and regression test

Type: AFK · US: 7, 51 (see [PRD](../prd.md))

## What to build

Run the CLI on the real dataset fetched by the download script, commit the two result files, and add a regression
test that re-runs the real file and compares against the committed results, skipped when the dataset is absent.

## Acceptance criteria

- [x] Result files for the real dataset committed
- [x] Regression test passes with the dataset present and is skipped (not failed) without it
- [x] Results inspected against an independent computation before committing

## Blocked by

- [#1](01-tracer-bullet.md)
