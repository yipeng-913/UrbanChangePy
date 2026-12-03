from geopandas import GeoDataFrame
from shapely.geometry import box

from urbanchangepy.matching.building_matching import match_buildings
from urbanchangepy.matching.change_detection import detect_changes


def test_detects_four_types_of_building_change():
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

def test_conflicting_matches_keep_the_higher_iou():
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