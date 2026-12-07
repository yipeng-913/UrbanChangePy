"""Shared synthetic geometry fixtures for Person 3 tests."""

import geopandas as gpd
import pytest
from shapely.geometry import box

from urbanchangepy.analysis.grid import create_grid


@pytest.fixture
def sample_grid() -> gpd.GeoDataFrame:
    """Return two adjacent 100-metre cells in the test CRS."""
    return create_grid((0, 0, 200, 100), "EPSG:32632")


@pytest.fixture
def sample_changes() -> gpd.GeoDataFrame:
    """Return matched, added, removed and uncertain synthetic footprints."""
    a = [box(90, 0, 110, 10), None, box(10, 10, 20, 20),
         box(40, 40, 50, 50), box(60, 60, 70, 70)]
    b = [box(90, 0, 120, 10), box(120, 20, 130, 30), None, None,
         box(60, 60, 70, 70)]
    result = gpd.GeoDataFrame({
        "change_type": ["modified", "new", "removed", "uncertain",
                        "unchanged"],
        "period_t1": ["2018-01"] * 5,
        "period_t2": ["2018-02"] * 5,
    }, geometry=[y if y is not None else x for x, y in zip(a, b)],
        crs="EPSG:32632")
    result["geometry_t1"] = gpd.GeoSeries(a, crs=result.crs)
    result["geometry_t2"] = gpd.GeoSeries(b, crs=result.crs)
    return result
