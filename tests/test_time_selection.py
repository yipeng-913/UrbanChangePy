"""Test time selection and endpoint summary compatibility."""

from types import SimpleNamespace

import geopandas as gpd
import pandas as pd
import pytest

from run_spatial_analysis import select_month_pairs
from urbanchangepy.analysis.temporal_analysis import (
    calculate_monthly_statistics,
)


def test_select_series_and_pair() -> None:
    """Select all adjacent pairs or one endpoint pair in a date range."""
    months = [SimpleNamespace(period=str(p)) for p in
              pd.period_range("2018-01", "2019-12", freq="M")]
    assert len(select_month_pairs(months)) == 23
    selected = select_month_pairs(months, "2018-03", "2018-06")
    assert len(selected) == 3
    assert selected[0][0].period == "2018-03"
    assert selected[-1][1].period == "2018-06"
    assert select_month_pairs(months, "2018-01", "2019-12", "pair") == [
        (months[0], months[-1])
    ]


@pytest.mark.parametrize("t1,t2,mode", [
    ("2018-01", None, "series"),
    (None, None, "pair"),
    ("2018-02", "2018-01", "pair"),
    ("2018-01", "2018-01", "pair"),
    ("2018-1", "2018-02", "series"),
    ("2018-01", "2018-03", "series"),
])
def test_invalid_selection(t1: str | None, t2: str | None,
                           mode: str) -> None:
    """Reject missing, invalid, reversed and unavailable months."""
    months = [SimpleNamespace(period=p) for p in ("2018-01", "2018-02")]
    with pytest.raises(ValueError):
        select_month_pairs(months, t1, t2, mode)


def test_endpoint_summary(sample_grid: gpd.GeoDataFrame,
                          sample_changes: gpd.GeoDataFrame) -> None:
    """Allow a long comparison only when explicitly requested."""
    from urbanchangepy.analysis.aggregation import aggregate_changes

    grid = aggregate_changes(sample_changes, sample_grid)
    grid["period_t2"] = "2019-12"
    with pytest.raises(ValueError):
        calculate_monthly_statistics([grid])
    result = calculate_monthly_statistics([grid], require_consecutive=False)
    assert result["period"].tolist() == ["2018-01", "2019-12"]
    assert result["interval_months"].iloc[1] == 23
    assert result["growth_rate_pct"].iloc[1] == -25
    with pytest.raises(ValueError):
        calculate_monthly_statistics([grid, grid], require_consecutive=False)
