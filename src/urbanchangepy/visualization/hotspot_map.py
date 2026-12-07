"""Map descriptive spatial growth concentration, not statistical hotspots."""

from math import ceil

import geopandas as gpd
import matplotlib.pyplot as plt
import pandas as pd
from matplotlib.axes import Axes
from matplotlib.cm import ScalarMappable
from matplotlib.colors import Normalize, to_rgba
from matplotlib.figure import Figure
from matplotlib.ticker import MaxNLocator


def plot_quarterly_hotspots(grid: gpd.GeoDataFrame, *, reference_ids: bool) -> Figure:
    """Plot quarterly addition totals on the same grid and color scale."""
    quarters = pd.PeriodIndex(grid["period_t2"], freq="M").asfreq("Q")
    totals = grid.assign(quarter=quarters).groupby(["quarter", "grid_id"])["new_count"].sum()
    periods = totals.index.get_level_values("quarter").unique()
    template = grid.drop_duplicates("grid_id").set_index("grid_id")
    columns = min(3, len(periods))
    rows = ceil(len(periods) / columns)
    fig, axes = plt.subplots(rows, columns, squeeze=False, layout="constrained",
                             figsize=(columns * 3.4, rows * 3.3))
    maximum = int(totals.max())
    scale = Normalize(vmin=0, vmax=max(1, maximum))
    palette = plt.get_cmap("Greens")
    zero_color = to_rgba("#f1f5f9")
    label = "Addition candidates" if reference_ids else "Additions"

    for quarter, ax in zip(periods, axes.flat):
        counts = totals.loc[quarter].reindex(template.index, fill_value=0)
        colors = [palette(scale(count)) if count else zero_color for count in counts]
        template.plot(ax=ax, color=colors, edgecolor="#cbd5e1", linewidth=0.25)
        month_count = grid.loc[quarters == quarter, "period_t2"].nunique()
        ax.set_title(f"{quarter.year} Q{quarter.quarter}  ·  {counts.sum():,}"
                     + (f"  ({month_count} mo.)" if month_count < 3 else ""))
        ax.set_axis_off()
    for ax in list(axes.flat)[len(periods):]:
        ax.set_visible(False)
    if maximum:
        bar = fig.colorbar(ScalarMappable(norm=scale, cmap=palette),
                           ax=list(axes.flat)[:len(periods)], shrink=0.75,
                           label=f"{label} per cell")
        bar.locator = MaxNLocator(integer=True)
        bar.update_ticks()
    fig.suptitle(f"Quarterly {label.lower()}")
    return fig


def plot_hotspot_map(
    grid: gpd.GeoDataFrame,
    column: str = "new_count",
    ax: Axes | None = None,
    *,
    metric_label: str | None = None,
) -> Axes:
    """Plot a grid metric as a choropleth and return the map axes."""
    if grid.empty or column not in grid:
        raise ValueError("A nonempty grid and valid metric are required")
    if ax is None:
        _, ax = plt.subplots(figsize=(9, 8))
    cmap = "RdBu" if grid[column].lt(0).any() else "Greens"
    options = {}
    if cmap == "RdBu":
        limit = float(grid[column].abs().max())
        options = {"vmin": -limit, "vmax": limit}
    grid.plot(ax=ax, column=column, cmap=cmap, legend=True,
              edgecolor="white",linewidth=0.35,
              missing_kwds={"color": "lightgrey"}, **options)
    #grid.boundary.plot(ax=ax, color="#475569", linewidth=0.65, zorder=3)
    ax.set_title(metric_label or f"Growth concentration: {column.replace('_', ' ')}")
    ax.set_axis_off()
    return ax
