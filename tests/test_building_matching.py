"""Unit tests for spatial candidates, IoU and greedy matching."""

import geopandas as gpd
import pytest
from shapely.geometry import Point, Polygon, box

from urbanchangepy.matching.building_matching import (
    calculate_iou,
    find_candidates,
    match_buildings,
    validate_matches,
)

CRS = "EPSG:32632"


def test_iou_values() -> None:
    """Verify identical, disjoint and partially overlapping polygons."""
    a = box(0, 0, 10, 10)
    assert calculate_iou(a, a) == 1.0
    assert calculate_iou(a, box(20, 0, 30, 10)) == 0.0
    assert calculate_iou(a, box(5, 0, 15, 10)) == pytest.approx(1 / 3)


def test_iou_roundoff_preserves_valid_matches() -> None:
    """Keep projected footprints matchable when overlay area rounds upward."""
    footprint = Polygon([
        (703428.0391241867, 3341003.7013234035),
        (703414.5917673899, 3341003.4518978056),
        (703414.2855180015, 3341019.963321816),
        (703427.7328545251, 3341020.212748153),
    ])
    layer = gpd.GeoDataFrame(geometry=[footprint], crs=CRS)
    matches = match_buildings(layer, layer)
    assert matches == [(0, 0, 1.0)]
    validate_matches(matches, len(layer), len(layer))


def test_iou_rejects_non_polygon() -> None:
    """Reject non-polygon geometry before area calculations."""
    with pytest.raises(ValueError):
        calculate_iou(Point(0, 0), box(0, 0, 1, 1))


def test_candidates_and_greedy_conflict() -> None:
    """Select the best match using positions, not index labels."""
    a = gpd.GeoDataFrame(
        geometry=[box(0, 0, 10, 10), box(1, 0, 11, 10)],
        index=[50, 80], crs=CRS,
    )
    b = gpd.GeoDataFrame(
        geometry=[box(1, 0, 11, 10), box(50, 50, 60, 60)],
        index=[200, 300], crs=CRS,
    )
    assert set(find_candidates(a, b)) == {(0, 0), (1, 0)}
    assert match_buildings(a, b) == [(1, 0, 1.0)]


def test_threshold_and_touching_boundaries() -> None:
    """Exclude low-IoU and boundary-only intersections."""
    a = gpd.GeoDataFrame(geometry=[box(0, 0, 10, 10)], crs=CRS)
    b = gpd.GeoDataFrame(
        geometry=[box(5, 0, 15, 10), box(10, 0, 20, 10)], crs=CRS
    )
    assert len(find_candidates(a, b)) == 2
    assert match_buildings(a, b) == []
    assert match_buildings(a, b, 0.3)[0][:2] == (0, 0)


def test_invalid_inputs() -> None:
    """Reject mismatched CRS, invalid thresholds and duplicate matches."""
    a = gpd.GeoDataFrame(geometry=[box(0, 0, 10, 10)], crs=CRS)
    b = a.set_crs("EPSG:4326", allow_override=True)
    with pytest.raises(ValueError):
        match_buildings(a, b)
    with pytest.raises(ValueError):
        match_buildings(a, a, 0)
    with pytest.raises(ValueError):
        validate_matches([(0, 0, 1), (0, 0, 1)], 1, 1)
    with pytest.raises(ValueError):
        validate_matches([(0.0, 0, 1)], 1, 1)


def test_empty_layer() -> None:
    """Allow empty layers in the low-level vector matching interface."""
    a = gpd.GeoDataFrame(geometry=[], crs=CRS)
    assert match_buildings(a, a) == []
