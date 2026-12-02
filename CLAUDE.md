# Ad Performance Aggregator — FV-SEC001 challenge submission

CLI that aggregates a ~1GB ad-performance CSV by `campaign_id` and writes
`results/top10_ctr.csv` and `results/top10_cpa.csv`.

- Spec: [docs/challenge.md](docs/challenge.md) (copy of the official README, the source of truth)
- How to submit: [docs/submission-guide.md](docs/submission-guide.md)

## Data

`scripts/fetch_data.sh` downloads the dataset, verifies SHA-256, unzips to `data/ad_data.csv`.
`data/` is git-ignored: never commit the dataset (1GB, over GitHub's 100MB limit).

Facts measured on the real file:
- 1,043,304,870 bytes, 26,843,544 data rows plus header, **CRLF line endings**
- Only 50 campaigns (`CMP001`–`CMP050`), dates 2025-01-01..2025-06-30; (campaign, date) pairs repeat — sum every row
- Clean: no malformed rows, no zero impressions, no clicks > impressions
- 326,361 rows have conversions = 0, but no campaign has zero total conversions,
  so the CPA = null path is only exercised by tests
- `spend` has at most 2 decimals (integer cents are exact); per-campaign impression totals reach 1.37e10 (needs 64-bit ints)

## Decisions made

- Standalone repo (not a fork of the challenge repo); output CSVs in `results/` are committed
- Reviewers reproduce the input with `scripts/fetch_data.sh`

## Open questions (still to decide)

Language; numeric semantics (rounding of CTR/CPA/spend, tie-breaking in top 10, null CPA rendering);
malformed-row policy; how to measure time/peak memory; test plan; Dockerfile.

## PROMPTS.md

The challenge asks for raw, unedited prompts. Regenerate before each submission commit:

```bash
scripts/export_prompts.py ../recruitment . > PROMPTS.md
```

`../recruitment` holds the first session (setup, data profiling, repo creation).
Never hand-edit PROMPTS.md.
