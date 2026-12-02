# #4 Malformed rows and strict mode

Type: AFK · US: 5, 6, 24, 25 (see [PRD](../prd.md))

## What to build

Bad rows (per [CLAUDE.md](../../CLAUDE.md) "Malformed-input policy") are skipped and counted, the first few reported on stderr with
line numbers, and the end-of-run summary lists rows processed, rows skipped, elapsed time and output paths.
`--strict` fails on the first bad row instead. Dates and logical constraints are deliberately not validated.

## Acceptance criteria

- [x] Each bad-row category in the policy is skipped and counted (parametrized)
- [x] Reported line numbers are correct, including with CRLF and BOM input
- [x] Rows with an invalid date or clicks > impressions are NOT skipped
- [x] `--strict` exits 1 on the first bad row with its line number
- [x] Summary goes to stderr; stdout stays empty

## Blocked by

- [#3](03-file-and-header-errors.md)
