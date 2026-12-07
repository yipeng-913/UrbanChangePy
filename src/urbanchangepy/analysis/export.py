"""Export analysis tables and maps without losing source geometry columns."""

from pathlib import Path

import geopandas as gpd
import matplotlib.pyplot as plt
import pandas as pd

from urbanchangepy.visualization.change_map import plot_change_map
from urbanchangepy.visualization.charts import (
    plot_endpoint_counts,
    plot_monthly_events,
    plot_temporal_trend,
)
from urbanchangepy.visualization.hotspot_map import plot_hotspot_map, plot_quarterly_hotspots


def _geojson_layer(layer: gpd.GeoDataFrame) -> gpd.GeoDataFrame:
    """Convert to WGS84 and retain secondary geometries as WKT attributes."""
    result = layer.copy()
    for col in ("geometry_t1", "geometry_t2"):
        if col in result:
            result[f"{col}_wkt"] = result[col].to_crs(4326).to_wkt()
            result = result.drop(columns=col)
    return result.to_crs(4326)


def export_results(
    changes: gpd.GeoDataFrame,
    grid: gpd.GeoDataFrame,
    monthly: pd.DataFrame,
    output_directory: str | Path = "outputs",
    *,
    mode: str = "pair",
) -> None:
    """Write analysis tables and figures for the selected comparison mode.

    GeoJSON geometry and secondary WKT use EPSG:4326. Area and distance
    attributes remain metric, as calculated in the original projected CRS.
    """
    if mode not in ("pair", "series"):
        raise ValueError("Mode must be 'pair' or 'series'")
    output = Path(output_directory)
    output.mkdir(parents=True, exist_ok=True)
    _geojson_layer(changes).to_file(
        output / "building_changes.geojson", driver="GeoJSON", index=False
    )
    _geojson_layer(grid).to_file(
        output / "grid_statistics.geojson", driver="GeoJSON", index=False
    )
    monthly.to_csv(output / "monthly_statistics.csv", index=False)
    reference_ids = (
        "analysis_method" in grid and grid["analysis_method"].eq("reference_ids").all()
    )
    if mode == "series":
        figures = (
            ("monthly_change_candidates.png",
             plot_monthly_events(monthly, changes, reference_ids=reference_ids).figure),
            ("quarterly_hotspot_maps.png",
             plot_quarterly_hotspots(grid, reference_ids=reference_ids)),
            ("temporal_trend.png", plot_temporal_trend(monthly).figure),
        )
    else:
        first, last = monthly["period"].iloc[[0, -1]]
        date_range = f"between {first} and {last}"
        recent_changes = changes[changes["period_t2"] == last]
        recent_grid = grid[grid["period_t2"] == last]
        hotspot_label = "New building candidates" if reference_ids else "Growth hotspots"
        figures = (
            ("change_map.png", plot_change_map(
                recent_changes, reference_ids=reference_ids,
                title=f"Building changes {date_range}",
            ).figure),
            ("growth_hotspot_map.png", plot_hotspot_map(
                recent_grid, metric_label=f"{hotspot_label} {date_range}",
            ).figure),
            ("temporal_trend.png", plot_endpoint_counts(monthly).figure),
        )
    for name, figure in figures:
        figure.savefig(output / name, dpi=180, bbox_inches="tight")
        plt.close(figure)
