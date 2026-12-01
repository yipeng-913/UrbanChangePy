"""Tests for geospatial metadata and cross-dataset validation."""

import geopandas as gpd
import pytest
import rasterio
from rasterio.transform import from_origin
from shapely.geometry import Point, box

from urbanchangepy.preprocessing.validation import (
    check_spatial_overlap,
    reproject_vector,
    validate_crs,
    validate_raster_metadata,
    validate_vector_data,
)


def create_raster(path, *, crs="EPSG:3857", count=3, transform=None):
    """Write a small raster with configurable metadata."""
    if transform is None:
        transform = from_origin(0, 100, 10, 10)
    with rasterio.open(
        path,
        "w",
        driver="GTiff",
        width=10,
        height=10,
        count=count,
        dtype="uint8",
        crs=crs,
        transform=transform,
    ):
        pass


def test_validate_crs_returns_dataset_crs_and_checks_expected_crs():
    """Return normalized CRS and reject a mismatch."""
    footprints = gpd.GeoDataFrame(
        geometry=[Point(0, 0)],
        crs="EPSG:4326",
    )

    assert validate_crs(footprints).to_epsg() == 4326
    with pytest.raises(ValueError, match="CRS mismatch"):
        validate_crs(footprints, expected_crs="EPSG:3857")


def test_validate_crs_requires_a_defined_crs():
    """Reject vector data whose CRS is undefined."""
    footprints = gpd.GeoDataFrame(geometry=[Point(0, 0)])

    with pytest.raises(ValueError, match="no CRS"):
        validate_crs(footprints)


def test_reproject_vector_returns_new_data_in_target_crs():
    """Reproject coordinates while leaving the source frame unchanged."""
    footprints = gpd.GeoDataFrame(
        {"building_id": ["building-1"]},
        geometry=[Point(1, 1)],
        crs="EPSG:4326",
    )

    projected = reproject_vector(footprints, "EPSG:3857")

    assert projected is not footprints
    assert projected.crs.to_epsg() == 3857
    assert projected.geometry.iloc[0].x == pytest.approx(111319.49, rel=1e-5)
    assert footprints.crs.to_epsg() == 4326


def test_reproject_vector_rejects_missing_source_crs():
    """Require a source CRS before reprojection."""
    footprints = gpd.GeoDataFrame(geometry=[Point(1, 1)])

    with pytest.raises(ValueError, match="no CRS"):
        reproject_vector(footprints, "EPSG:3857")


def test_check_spatial_overlap_handles_different_crs():
    """Transform extents into a shared CRS before comparison."""
    geographic = gpd.GeoDataFrame(
        geometry=[box(0, 0, 1, 1)],
        crs="EPSG:4326",
    )
    projected = gpd.GeoDataFrame(
        geometry=[box(0, 0, 111320, 111320)],
        crs="EPSG:3857",
    )
    separated = gpd.GeoDataFrame(
        geometry=[box(3, 3, 4, 4)],
        crs="EPSG:4326",
    )

    assert check_spatial_overlap(geographic, projected)
    assert not check_spatial_overlap(geographic, separated)


def test_check_spatial_overlap_rejects_empty_vectors():
    """An empty vector layer has no extent to compare."""
    empty = gpd.GeoDataFrame(geometry=[], crs="EPSG:4326")
    other = gpd.GeoDataFrame(geometry=[Point(0, 0)], crs="EPSG:4326")

    with pytest.raises(ValueError, match="empty vector"):
        check_spatial_overlap(empty, other)


def test_check_spatial_overlap_supports_raster_and_vector(tmp_path):
    """Compare a raster extent with a vector extent."""
    raster_path = tmp_path / "image.tif"
    create_raster(raster_path)
    footprints = gpd.GeoDataFrame(
        geometry=[box(20, 20, 40, 40)],
        crs="EPSG:3857",
    )

    with rasterio.open(raster_path) as raster:
        assert check_spatial_overlap(raster, footprints)


def test_validate_raster_metadata_accepts_valid_dataset(tmp_path):
    """Accept positive dimensions, bands, CRS, and geotransform."""
    raster_path = tmp_path / "image.tif"
    create_raster(raster_path, count=4)

    with rasterio.open(raster_path) as raster:
        assert validate_raster_metadata(
            raster,
            min_bands=4,
            expected_crs="EPSG:3857",
        ) is None


def test_validate_raster_metadata_checks_band_count_and_crs(tmp_path):
    """Reject insufficient bands and unexpected CRS."""
    raster_path = tmp_path / "image.tif"
    create_raster(raster_path, count=1)

    with rasterio.open(raster_path) as raster:
        with pytest.raises(ValueError, match="at least 2 required"):
            validate_raster_metadata(raster, min_bands=2)
        with pytest.raises(ValueError, match="CRS mismatch"):
            validate_raster_metadata(raster, expected_crs="EPSG:4326")


def test_validate_raster_metadata_requires_crs(tmp_path):
    """Reject a raster without a CRS."""
    raster_path = tmp_path / "image.tif"
    create_raster(raster_path, crs=None)

    with rasterio.open(raster_path) as raster:
        with pytest.raises(ValueError, match="no CRS"):
            validate_raster_metadata(raster)


def test_validate_vector_data_checks_crs_geometry_and_ids():
    """Validate all required properties of a footprint layer."""
    valid = gpd.GeoDataFrame(
        {"building_id": ["building-1"]},
        geometry=[box(0, 0, 1, 1)],
        crs="EPSG:4326",
    )
    missing_id = gpd.GeoDataFrame(
        {"building_id": [None]},
        geometry=[box(0, 0, 1, 1)],
        crs="EPSG:4326",
    )

    assert validate_vector_data(valid) is None
    with pytest.raises(ValueError, match="missing building IDs"):
        validate_vector_data(missing_id)
