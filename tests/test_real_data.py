from pathlib import Path

import pytest

from aggregator import main

REPO_ROOT = Path(__file__).parent.parent
DATASET = REPO_ROOT / "data" / "ad_data.csv"
RESULTS = REPO_ROOT / "results"

pytestmark = [
    pytest.mark.real_data,
    pytest.mark.skipif(not DATASET.exists(), reason="dataset missing: run scripts/fetch_data.sh"),
]


@pytest.mark.parametrize("strategy", ["parallel", "streaming", "polars"])
def test_real_dataset_reproduces_committed_results(tmp_path, strategy):
    if strategy == "polars":
        pytest.importorskip("polars")
    assert main(["--input", str(DATASET), "--output", str(tmp_path), "--strategy", strategy]) == 0
    for name in ("top10_ctr.csv", "top10_cpa.csv"):
        assert (tmp_path / name).read_bytes() == (RESULTS / name).read_bytes(), name
