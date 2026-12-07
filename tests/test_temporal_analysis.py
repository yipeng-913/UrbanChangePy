"""Test monthly stock, events and fixed-grid time ordering."""

import geopandas as gpd
import pandas as pd
import pytest

from urbanchangepy.analysis.aggregation import aggregate_changes
from urbanchangepy.analysis.temporal_analysis import (
    calculate_monthly_statistics,
)


def test_monthly_baseline(sample_grid: gpd.GeoDataFrame,
                          sample_changes: gpd.GeoDataFrame) -> None:
    """Produce two months from one interval with an undefined baseline."""
    grid = aggregate_changes(sample_changes, sample_grid)
    result = calculate_monthly_statistics([grid])
    assert result["period"].tolist() == ["2018-01", "2018-02"]
    assert result["building_count"].tolist() == [4, 3]
    assert pd.isna(result.loc[0, "growth_rate_pct"])
    assert result.loc[1, "growth_rate_pct"] == -25
    assert result.loc[1, "net_change"] == 0
    assert result.loc[1, "uncertain_count"] == 1


def test_nonconsecutive_periods(sample_grid: gpd.GeoDataFrame,
                                sample_changes: gpd.GeoDataFrame) -> None:
    """Reject gaps in comparisons instead of treating them as one month."""
    grid = aggregate_changes(sample_changes, sample_grid)
    grid["period_t2"] = "2018-03"
    with pytest.raises(ValueError):
        calculate_monthly_statistics([grid])


def test_twenty_four_months(sample_grid: gpd.GeoDataFrame) -> None:
    """Use 23 consecutive intervals to obtain exactly 24 stock rows."""
    from shapely.geometry import box

    shape = box(10, 10, 20, 20)
    changes = gpd.GeoDataFrame({"change_type": ["unchanged"]},
                               geometry=[shape], crs=sample_grid.crs)
    for suffix in ("t1", "t2"):
        changes[f"geometry_{suffix}"] = gpd.GeoSeries(
            [shape], crs=changes.crs
        )
    aggregated = aggregate_changes(changes, sample_grid)
    comparisons = []
    months = pd.period_range("2018-01", "2019-12", freq="M")
    for t1, t2 in zip(months[:-1], months[1:]):
        grid = aggregated.copy()
        grid["period_t1"] = str(t1)
        grid["period_t2"] = str(t2)
        comparisons.append(grid)
    monthly = calculate_monthly_statistics(comparisons)
    assert len(monthly) == 24
    assert monthly["building_count"].eq(1).all()
    assert monthly["growth_rate_pct"].iloc[1:].eq(0).all()
