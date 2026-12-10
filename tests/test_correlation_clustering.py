import pandas as pd
import pytest

from data_pipeline.correlation_clustering import (calculate_correlation, perform_clustering,)


def test_correlation():
    df = pd.DataFrame({
        "funding": [10, 20, 30, 40],
        "valuation": [100, 200, 300, 400]
    })

    result = calculate_correlation(
        df, ["funding", "valuation"]
    )

    assert result.loc["funding", "valuation"] == pytest.approx(1.0)


def test_clustering():
    df = pd.DataFrame({
        "funding": [10, 12, 100, 110],
        "valuation": [20, 25, 200, 220]
    })

    result, score = perform_clustering(
        df, ["funding", "valuation"], k=2
    )

    assert result["Cluster"].nunique() == 2
    assert len(result) == 4
    assert -1 <= score <= 1


def test_invalid_clusters():
    df = pd.DataFrame({
        "funding": [10, 20, 30],
        "valuation": [100, 200, 300]
    })

    with pytest.raises(ValueError):
        perform_clustering(
            df, ["funding", "valuation"], k=1
        )