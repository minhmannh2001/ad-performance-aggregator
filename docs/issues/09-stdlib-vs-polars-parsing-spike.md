# #9 stdlib vs Polars parsing spike

Type: HITL · US: 45 (see [PRD](../prd.md))

## What to build

A throwaway exploration (not committed as solution code) that feeds edge-case numeric inputs to both the stdlib
parser and Polars' native casts and shows how they differ. Human checkpoint: the candidate reviews the observed
differences before they are pinned.

## Acceptance criteria

- [ ] Covers at least leading/trailing spaces, leading `+`, underscores, non-ASCII digits, spend with >2 decimals
- [ ] Observed behavior per parser shown to and reviewed by the candidate

## Blocked by

- [#1](01-tracer-bullet.md)
