# #2 Null CTR and CPA

Type: AFK · US: 15–17 (see [PRD](../prd.md))

## What to build

Campaigns with zero total conversions get an empty CPA cell and are excluded from the lowest-CPA list;
campaigns with zero total impressions get an empty CTR cell and are excluded from the highest-CTR list.
A campaign missing one metric stays eligible for the other list.

## Acceptance criteria

- [x] Zero-conversion campaign: empty CPA cell, absent from top CPA, present in top CTR when it qualifies
- [x] Zero-impression campaign: empty CTR cell, absent from top CTR, present in top CPA when it qualifies
- [x] No division-by-zero path reachable from any input

## Blocked by

- [#1](01-tracer-bullet.md)
