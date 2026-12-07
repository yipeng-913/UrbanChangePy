"""Test building change map construction."""

import geopandas as gpd
import matplotlib.pyplot as plt

from urbanchangepy.visualization.change_map import plot_change_map


def test_plot_change_map(sample_changes: gpd.GeoDataFrame) -> None:
    """Check the category legend and close the test figure."""
    ax = plot_change_map(sample_changes)
    try:
        assert len(ax.get_legend().get_texts()) == 5
    finally:
        plt.close(ax.figure)
