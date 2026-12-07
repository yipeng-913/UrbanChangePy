"""Test monthly time-series chart construction."""

import matplotlib.pyplot as plt
import pandas as pd

from urbanchangepy.visualization.charts import plot_temporal_trend


def test_plot_temporal_trend() -> None:
    """Plot two observations and verify their numeric values."""
    monthly = pd.DataFrame({"period": ["2018-01", "2018-02"],
                            "building_count": [3, 5]})
    ax = plot_temporal_trend(monthly)
    try:
        assert list(ax.lines[0].get_ydata()) == [3, 5]
    finally:
        plt.close(ax.figure)
