"""Test the spatial growth concentration map."""

import geopandas as gpd
import matplotlib.pyplot as plt
import pandas as pd
import pytest

from urbanchangepy.visualization.hotspot_map import plot_hotspot_map, plot_quarterly_hotspots


def test_plot_hotspot_map(sample_grid: gpd.GeoDataFrame) -> None:
    """Create a grid choropleth for a valid metric."""
    sample_grid["new_count"] = [0, 2]
    ax = plot_hotspot_map(sample_grid)
    try:
        assert ax.collections
    finally:
        plt.close(ax.figure)
    with pytest.raises(ValueError):
        plot_hotspot_map(sample_grid, "missing_metric")


def test_quarterly_hotspots_share_scale_with_zero_cells(sample_grid) -> None:
    grid = pd.concat([
        sample_grid.assign(period_t2="2018-03", new_count=[0, 2]),
        sample_grid.assign(period_t2="2018-04", new_count=[1, 0]),
        sample_grid.assign(period_t2="2018-05", new_count=[3, 0]),
    ], ignore_index=True)
    figure = plot_quarterly_hotspots(grid, reference_ids=True)
    try:
        assert [ax.get_title() for ax in figure.axes[:2]] == [
            "2018 Q1  ·  2  (1 mo.)", "2018 Q2  ·  4  (2 mo.)",
        ]
        assert figure.axes[-1].get_ylim() == pytest.approx((0, 4))
    finally:
        plt.close(figure)
