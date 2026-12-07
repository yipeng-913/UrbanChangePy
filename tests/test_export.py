"""Test all requested output files using synthetic data."""

from pathlib import Path

import geopandas as gpd

from urbanchangepy.analysis.aggregation import aggregate_changes
from urbanchangepy.analysis.export import export_results
from urbanchangepy.analysis.temporal_analysis import (
    calculate_monthly_statistics,
)


def test_export_results(tmp_path: Path, sample_grid: gpd.GeoDataFrame,
                        sample_changes: gpd.GeoDataFrame) -> None:
    """Write and reopen all exports, preserving source WKT geometries."""
    grid = aggregate_changes(sample_changes, sample_grid)
    monthly = calculate_monthly_statistics([grid])
    export_results(sample_changes, grid, monthly, tmp_path)
    expected = {"building_changes.geojson", "grid_statistics.geojson",
                "monthly_statistics.csv", "change_map.png",
                "growth_hotspot_map.png", "temporal_trend.png"}
    assert {p.name for p in tmp_path.iterdir()} == expected
    saved = gpd.read_file(tmp_path / "building_changes.geojson")
    assert saved.crs.to_epsg() == 4326
    assert "geometry_t1_wkt" in saved
    assert len(saved) == len(sample_changes)
