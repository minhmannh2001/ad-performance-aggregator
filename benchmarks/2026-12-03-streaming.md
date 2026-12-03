# Benchmark: streaming

Date: 2026-12-03. Each case runs `python aggregator.py --input <input> --output <tmp dir> <case>`.

## Machine

| Item | Value |
|---|---|
| Commit | 254a475 |
| CPU | Apple M4 |
| Cores | 10 |
| RAM | 16 GB |
| OS | macOS-26.3.1-arm64-arm-64bit |
| Python | 3.11.9 |
| Polars | 1.42.1 |
| Disk | SSD |
| Input | data/ad_data.csv (1,043 MB) |
| Load before | 1.92 / 5.38 / 5.88 (1 / 5 / 15 min) |
| Swap before | 450 MB used |

## Results

3 measured runs per case, after 1 warm-up run.

| Case | Median time | Min–max | Peak RSS (median) |
|---|---|---|---|
| `--strategy streaming` | 26.65 s | 26.57–27.09 s | 19 MB |

## Method and limits

- Wall time covers the whole CLI process, including Python start-up.
- Peak RSS is the largest sample of RSS summed over the CLI process and all its descendants, sampled every
  50 ms. Spikes shorter than that can be missed, and summing double-counts pages shared
  between processes (e.g. the interpreter), so multi-process figures are an upper bound.
- Warm OS page cache only (the warm-up run reads the file first). Cold-cache runs would need `sudo purge`
  and are not reported.
