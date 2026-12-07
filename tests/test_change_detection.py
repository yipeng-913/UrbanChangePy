"""Tests for preliminary change classification and nullable row positions."""

import geopandas as gpd
import pytest
from shapely.geometry import box

from urbanchangepy.matching import detect_changes, match_buildings

CRS = "EPSG:32632"


def test_four_candidate_types() -> None:
    """Classify unchanged, modified, new and removed footprint candidates."""
    a = gpd.GeoDataFrame(
        geometry=[box(0, 0, 10, 10), box(20, 0, 30, 10),
                  box(40, 0, 50, 10)], crs=CRS
    )
    b = gpd.GeoDataFrame(
        geometry=[box(0, 0, 10, 10), box(20, 0, 32, 10),
                  box(60, 0, 70, 10)], crs=CRS
    )
    changes = detect_changes(a, b, match_buildings(a, b))
    assert changes.set_index("candidate_type")["area_change_m2"].to_dict() == {
        "unchanged": 0.0, "modified": 20.0, "removed": -100.0, "new": 100.0,
    }
    assert str(changes["id_t1"].dtype) == "Int64"
    assert changes.crs == a.crs


def test_area_tolerance() -> None:
    """Treat small shape differences as unchanged using default tolerances."""
    a = gpd.GeoDataFrame(geometry=[box(0, 0, 10, 10)], crs=CRS)
    b = gpd.GeoDataFrame(geometry=[box(0, 0, 10.1, 10)], crs=CRS)
    matches = match_buildings(a, b)
    assert detect_changes(a, b, matches).iloc[0].change_type == "unchanged"
    strict = detect_changes(a, b, matches, unchanged_iou=1.0)
    assert strict.iloc[0].change_type == "modified"


def test_empty_result_and_invalid_threshold() -> None:
    """Return a typed empty change table and reject invalid tolerances."""
    a = gpd.GeoDataFrame(geometry=[], crs=CRS)
    assert detect_changes(a, a, []).empty
    with pytest.raises(ValueError):
        detect_changes(a, a, [], area_tolerance=-0.1)
