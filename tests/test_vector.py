"""Tests for vector data loading and validation."""

import json

import geopandas as gpd
import pytest
from shapely.geometry import Point, Polygon

from urbanchangepy.preprocessing.vector import (
    check_building_ids,
    load_building_footprints,
    validate_geometries,
)


def make_footprints(geometries, building_ids=None):
    """Create a GeoDataFrame for validator tests."""
    if building_ids is None:
        building_ids = [
            f"building-{index}" for index in range(len(geometries))
        ]
    return gpd.GeoDataFrame(
        {"building_id": building_ids},
        geometry=geometries,
        crs="EPSG:4326",
    )


def test_load_building_footprints(tmp_path):
    """Load a GeoJSON file and preserve its properties and geometry."""
    geojson_path = tmp_path / "buildings.geojson"
    geojson_path.write_text(
        json.dumps(
            {
                "type": "FeatureCollection",
                "features": [
                    {
                        "type": "Feature",
                        "properties": {"building_id": "building-1"},
                        "geometry": {
                            "type": "Polygon",
                            "coordinates": [
                                [[0, 0], [1, 0], [1, 1], [0, 1], [0, 0]]
                            ],
                        },
                    }
                ],
            }
        ),
        encoding="utf-8",
    )

    footprints = load_building_footprints(geojson_path)

    assert len(footprints) == 1
    assert footprints.loc[0, "building_id"] == "building-1"
    assert footprints.geometry.iloc[0].is_valid


def test_load_building_footprints_missing_file():
    """Raise a clear error for a missing GeoJSON file."""
    with pytest.raises(FileNotFoundError):
        load_building_footprints("missing.geojson")


def test_load_building_footprints_unsupported_format(tmp_path):
    """Reject non-GeoJSON vector formats."""
    path = tmp_path / "buildings.shp"
    path.touch()

    with pytest.raises(ValueError, match="Unsupported vector file format"):
        load_building_footprints(path)


def test_validate_geometries_accepts_valid_shapes():
    """Accept valid, non-empty building geometries."""
    footprints = make_footprints([Polygon([(0, 0), (1, 0), (1, 1), (0, 1)])])

    assert validate_geometries(footprints) is None


def test_validate_geometries_reports_missing_empty_and_invalid():
    """Report all missing, empty, and invalid geometry rows."""
    invalid_polygon = Polygon([(0, 0), (1, 1), (1, 0), (0, 1), (0, 0)])
    footprints = make_footprints([None, Polygon(), invalid_polygon])

    with pytest.raises(ValueError) as error:
        validate_geometries(footprints)

    message = str(error.value)
    assert "missing geometries at rows [0]" in message
    assert "empty geometries at rows [1]" in message
    assert "invalid geometries at rows [2]" in message


def test_validate_geometries_requires_geodataframe():
    """Reject a plain table that has no geometry semantics."""
    with pytest.raises(TypeError, match="GeoDataFrame"):
        validate_geometries({"building_id": ["building-1"]})


def test_check_building_ids_accepts_unique_ids():
    """Accept unique, non-empty IDs."""
    footprints = make_footprints([Point(0, 0), Point(1, 1)])

    assert check_building_ids(footprints) is None


def test_check_building_ids_reports_missing_and_duplicate_ids():
    """Report null, blank, and repeated building IDs."""
    footprints = make_footprints(
        [Point(0, 0), Point(1, 1), Point(2, 2), Point(3, 3)],
        ["duplicate", "duplicate", None, "   "],
    )

    with pytest.raises(ValueError) as error:
        check_building_ids(footprints)

    message = str(error.value)
    assert "missing building IDs at rows [2, 3]" in message
    assert "duplicate building IDs at rows [0, 1]" in message


def test_check_building_ids_requires_id_column():
    """Report a missing ID column."""
    footprints = gpd.GeoDataFrame(geometry=[Point(0, 0)], crs="EPSG:4326")

    with pytest.raises(ValueError, match="Missing building ID column"):
        check_building_ids(footprints)


def test_check_building_ids_accepts_custom_column():
    """Allow callers to select the building ID column name."""
    footprints = gpd.GeoDataFrame(
        {"id": ["building-1"]},
        geometry=[Point(0, 0)],
        crs="EPSG:4326",
    )

    assert check_building_ids(footprints, id_column="id") is None
