# #11 Docker

Type: AFK · US: 53 (see [PRD](../prd.md))

## What to build

A container image that runs the default strategy with only the standard library, input mounted read-only and
results mounted, with a build context that excludes the dataset ([CLAUDE.md](../../CLAUDE.md) "Docker").

## Acceptance criteria

- [x] Image builds without sending the dataset in the build context
- [x] Running the documented command on the real dataset reproduces the committed results
- [x] Output files on the host are owned by the host user when using the documented flags

## Blocked by

- [#10](10-polars-strategy.md)
