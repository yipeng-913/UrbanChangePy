"""Test count assignment, cross-cell area and uncertainty handling."""

import geopandas as gpd
import pytest
from shapely.geometry import box

from urbanchangepy.analysis.aggregation import aggregate_changes


def test_aggregation(sample_grid: gpd.GeoDataFrame,
                     sample_changes: gpd.GeoDataFrame) -> None:
    """Conserve counts and split areas; exclude uncertain event deltas."""
    result = aggregate_changes(sample_changes, sample_grid)
    assert result["building_count_t1"].tolist() == [4, 0]
    assert result["building_count_t2"].tolist() == [1, 2]
    assert result["new_count"].sum() == 1
    assert result["removed_count"].sum() == 1
    assert result["modified_count"].sum() == 1
    assert result["uncertain_count"].sum() == 1
    assert result["uncertain_intersection_count"].tolist() == [1, 0]
    assert result["coverage_area_t1_m2"].tolist() == [400, 100]
    assert result["coverage_area_t2_m2"].tolist() == [200, 300]
    assert result["area_change_m2"].tolist() == [-100, 200]
    assert result["net_change"].sum() == 0
    assert result["observed_net_change"].sum() == -1


def test_overlap_coverage(sample_grid: gpd.GeoDataFrame) -> None:
    """Union overlapping footprints rather than summing their areas."""
    shapes = [box(0, 0, 10, 10), box(5, 0, 15, 10)]
    changes = gpd.GeoDataFrame({"change_type": ["new", "new"]},
                               geometry=shapes, crs=sample_grid.crs)
    changes["geometry_t1"] = gpd.GeoSeries([None, None], crs=changes.crs)
    changes["geometry_t2"] = gpd.GeoSeries(shapes, crs=changes.crs)
    result = aggregate_changes(changes, sample_grid)
    assert result["coverage_area_t2_m2"].sum() == 150
    assert result["area_change_m2"].sum() == 200
    assert result["new_count"].sum() == 2


def test_invalid_schema(sample_grid: gpd.GeoDataFrame,
                        sample_changes: gpd.GeoDataFrame) -> None:
    """Reject missing original geometries and mismatched CRS."""
    with pytest.raises(ValueError):
        aggregate_changes(sample_changes.drop(columns="geometry_t1"),
                          sample_grid)
    with pytest.raises(ValueError):
        aggregate_changes(sample_changes, sample_grid.to_crs(32633))
