from geopandas import GeoDataFrame
import pytest
from shapely.geometry import box
from urbanchangepy.matching.building_matching import (
    calculate_iou,
    match_buildings,
)
from urbanchangepy.matching.change_detection import detect_changes


def test_detects_four_types_of_building_change() -> None:
    """Check all four change labels and their expected area differences."""
    before = GeoDataFrame(
        geometry=[box(0, 0, 10, 10), box(20, 0, 30, 10), box(40, 0, 50, 10)],
        crs="EPSG:32632",
    )
    after = GeoDataFrame(
        geometry=[box(0, 0, 10, 10), box(20, 0, 32, 10), box(60, 0, 70, 10)],
        crs="EPSG:32632",
    )

    matches = match_buildings(before, after, iou_threshold=0.5)
    changes = detect_changes(before, after, matches)

    assert len(matches) == 2
    assert len(changes) == 4
    assert changes.set_index("change_type")["area_change_m2"].to_dict() == {
        "unchanged": 0.0,
        "modified": 20.0,
        "possibly_removed": -100.0,
        "possibly_added": 100.0,
    }

def test_conflicting_matches_keep_the_higher_iou() -> None:
    """Assign the shared footprint to the candidate with the higher IoU."""
    before = GeoDataFrame(
        geometry=[box(0, 0, 10, 10), box(1, 0, 11, 10)],
        crs="EPSG:32632",
    )
    after = GeoDataFrame(
        geometry=[box(1, 0, 11, 10)],
        crs="EPSG:32632",
    )

    matches = match_buildings(before, after, iou_threshold=0.5)

    assert matches == [(1, 0, 1.0)]


def test_rejects_invalid_iou_threshold():
    """Reject an IoU threshold outside the valid range."""
    footprints = GeoDataFrame(
        geometry=[box(0, 0, 10, 10)],
        crs="EPSG:32632",
    )

    with pytest.raises(ValueError, match="between 0 and 1"):
        match_buildings(footprints, footprints, iou_threshold=1.1)


def test_rejects_mismatched_crs():
    """Reject matching between different coordinate systems."""
    before = GeoDataFrame(geometry=[box(0, 0, 10, 10)], crs="EPSG:32632")
    after = before.to_crs("EPSG:4326")

    with pytest.raises(ValueError, match="same CRS"):
        match_buildings(before, after)


def test_rejects_zero_union_area():
    """Reject IoU calculation when the union has zero area."""
    empty = box(0, 0, 10, 10).difference(box(0, 0, 10, 10))

    with pytest.raises(ValueError, match="positive union area"):
        calculate_iou(empty, empty)

def test_detect_changes_rejects_geographic_crs() -> None:
    """Reject area calculations when coordinates are in degrees."""
    footprints = GeoDataFrame(
        geometry=[box(9.0, 45.0, 9.001, 45.001)],
        crs="EPSG:4326",
    )

    with pytest.raises(ValueError, match="metre-based projected CRS"):
        detect_changes(footprints, footprints, [(0, 0, 1.0)])

def test_detect_changes_rejects_negative_match_position() -> None:
    """Reject negative row positions before indexing the footprints."""
    footprints = GeoDataFrame(
        geometry=[box(0, 0, 10, 10)],
        crs="EPSG:32632",
    )

    with pytest.raises(ValueError, match="T1 match position is out of range"):
        detect_changes(footprints, footprints, [(-1, 0, 1.0)])