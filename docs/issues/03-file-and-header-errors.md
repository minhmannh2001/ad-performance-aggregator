# #3 File and header errors

Type: AFK · US: 20–23, 26, 28 (see [PRD](../prd.md))

## What to build

The CLI handles input problems at the file and schema level: a missing or unreadable file and a header without a
required column stop the run with a one-line message and the data/IO exit code; columns are matched by name;
BOM and CRLF/LF are transparent; empty and header-only files produce header-only outputs. Exit codes follow
[CLAUDE.md](../../CLAUDE.md) "CLI".

## Acceptance criteria

- [x] Missing file and missing column: one stderr line, no traceback, exit code 1
- [x] Bad arguments: exit code 2
- [x] Reordered columns produce identical results
- [x] BOM, CRLF and LF inputs produce identical results
- [x] Empty and header-only files: both outputs contain only the header, exit code 0
- [x] CLI behavior verified by running it as a subprocess

## Blocked by

- [#1](01-tracer-bullet.md)
