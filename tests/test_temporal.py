"""Tests for loading and validating monthly data groups."""

import geopandas as gpd
import numpy as np
import pytest
import rasterio
from rasterio.transform import from_origin
from shapely.geometry import box

from urbanchangepy.preprocessing.temporal import (
    check_spatial_alignment,
    load_temporal_data,
    load_validated_temporal_series,
    validate_temporal_data,
)


def create_month(
    root,
    period,
    *,
    include_udm=True,
    image_transform=None,
    id_column="building_id",
    building_id="building-1",
    feature_count=1,
):
    """Create one AOI month with SpaceNet 7 paths and file names."""
    image_directory = root / "images"
    labels_directory = root / "labels"
    udm_directory = root / "UDM_masks"
    image_directory.mkdir(parents=True, exist_ok=True)
    labels_directory.mkdir(parents=True, exist_ok=True)
    udm_directory.mkdir(parents=True, exist_ok=True)

    month = period.replace("-", "_")
    stem = f"global_monthly_{month}_mosaic_aoi-test"
    image_path = image_directory / f"{stem}.tif"
    with rasterio.open(
        image_path,
        "w",
        driver="GTiff",
        width=4,
        height=4,
        count=4,
        dtype="uint8",
        crs="EPSG:3857",
        transform=image_transform or from_origin(0, 40, 10, 10),
    ) as image:
        image.write(np.zeros((4, 4, 4), dtype="uint8"))

    footprints = gpd.GeoDataFrame(
        {id_column: [building_id] * feature_count},
        geometry=[
            box(0.00005, 0.00005, 0.0002, 0.0002)
            for _ in range(feature_count)
        ],
        crs="EPSG:4326",
    )
    footprints.to_file(
        labels_directory / f"{stem}_Buildings.geojson",
        driver="GeoJSON",
    )

    if include_udm:
        udm_path = udm_directory / f"{stem}_UDM.tif"
        with rasterio.open(
            udm_path,
            "w",
            driver="GTiff",
            width=4,
            height=4,
            count=1,
            dtype="uint8",
            crs="EPSG:3857",
            transform=image_transform or from_origin(0, 40, 10, 10),
        ) as udm:
            udm.write(np.zeros((4, 4), dtype="uint8"), 1)


def test_load_temporal_data_reads_month_and_closes_rasters(tmp_path):
    """Load a date as its containing month and close owned resources."""
    create_month(tmp_path, "2020-06")

    with load_temporal_data(tmp_path, "2020-06-15") as item:
        assert item.period == "2020-06"
        assert item.image.width == 4
        assert len(item.footprints) == 1
        assert item.udm is not None
        assert item.udm.count == 1
        image = item.image
        udm = item.udm

    assert image.closed
    assert udm.closed


def test_load_temporal_data_accepts_underscore_month_and_optional_udm(
    tmp_path,
):
    """Normalize month separators and allow a month without a UDM."""
    create_month(tmp_path, "2020-06", include_udm=False)

    item = load_temporal_data(tmp_path, "2020_06")
    try:
        assert item.period == "2020-06"
        assert item.udm is None
        assert item.udm_path is None
    finally:
        item.close()


def test_load_temporal_data_requires_image_and_building_labels(tmp_path):
    """Raise a file error if required resources are missing."""
    with pytest.raises(FileNotFoundError, match="satellite image"):
        load_temporal_data(tmp_path, "2020-06")

    (tmp_path / "images").mkdir()
    image_path = (
        tmp_path / "images" / "global_monthly_2020_06_mosaic_aoi-test.tif"
    )
    image_path.touch()
    with pytest.raises(FileNotFoundError, match="building annotations"):
        load_temporal_data(tmp_path, "2020-06")


def test_load_temporal_data_rejects_ambiguous_month(tmp_path):
    """Reject multiple image files that map to one month."""
    create_month(tmp_path, "2020-06")
    duplicate = tmp_path / "images" / "another_monthly_2020_06_mosaic_aoi.tif"
    duplicate.touch()

    with pytest.raises(ValueError, match="Multiple files"):
        load_temporal_data(tmp_path, "2020-06")


def test_load_temporal_data_rejects_invalid_period(tmp_path):
    """Reject malformed month strings and impossible month numbers."""
    with pytest.raises(ValueError, match="Invalid temporal period"):
        load_temporal_data(tmp_path, "2020-13")
    with pytest.raises(ValueError, match="Invalid temporal period"):
        load_temporal_data(tmp_path, "June 2020")


def test_check_spatial_alignment_accepts_monthly_items(tmp_path):
    """Accept matching image grids and overlapping annotations."""
    create_month(tmp_path, "2020-06")
    create_month(tmp_path, "2020-07", include_udm=False)
    june = load_temporal_data(tmp_path, "2020-06")
    july = load_temporal_data(tmp_path, "2020-07")
    try:
        assert check_spatial_alignment([june, july]) is None
    finally:
        june.close()
        july.close()


def test_check_spatial_alignment_rejects_changed_image_grid(tmp_path):
    """Reject imagery months that use different pixel grids."""
    create_month(tmp_path, "2020-06")
    create_month(
        tmp_path,
        "2020-07",
        include_udm=False,
        image_transform=from_origin(10, 40, 10, 10),
    )
    june = load_temporal_data(tmp_path, "2020-06")
    july = load_temporal_data(tmp_path, "2020-07")
    try:
        with pytest.raises(ValueError, match="pixel grid differs"):
            check_spatial_alignment([june, july])
    finally:
        june.close()
        july.close()


def test_validate_temporal_data_accepts_contiguous_months_with_partial_udm(
    tmp_path,
):
    """Accept a complete image/label series when UDM coverage is partial."""
    create_month(tmp_path, "2020-06")
    create_month(tmp_path, "2020-07", include_udm=False)
    june = load_temporal_data(tmp_path, "2020-06")
    july = load_temporal_data(tmp_path, "2020-07")
    try:
        assert validate_temporal_data([june, july]) is None
    finally:
        june.close()
        july.close()


def test_validate_temporal_data_checks_month_gaps_and_udm_requirement(
    tmp_path,
):
    """Report missing intervening months and optionally required masks."""
    create_month(tmp_path, "2020-06", include_udm=False)
    create_month(tmp_path, "2020-08", include_udm=False)
    june = load_temporal_data(tmp_path, "2020-06")
    august = load_temporal_data(tmp_path, "2020-08")
    try:
        with pytest.raises(ValueError, match="2020-07"):
            validate_temporal_data([june, august])
        with pytest.raises(ValueError, match="UDM mask is missing"):
            validate_temporal_data([june], require_udm=True)
    finally:
        june.close()
        august.close()


def test_validate_temporal_data_rejects_duplicate_months_and_bad_ids(tmp_path):
    """Detect duplicate periods and invalid building identifiers."""
    create_month(tmp_path, "2020-06", building_id=None)
    first = load_temporal_data(tmp_path, "2020-06")
    second = load_temporal_data(tmp_path, "2020-06")
    try:
        with pytest.raises(ValueError, match="duplicate months"):
            validate_temporal_data([first, second])
        with pytest.raises(ValueError, match="missing building IDs"):
            validate_temporal_data([first])
    finally:
        first.close()
        second.close()


def test_validate_temporal_data_does_not_assume_placeholder_id_is_unique(
    tmp_path,
):
    """Treat raw repeated ``Id`` values as noncanonical unless requested."""
    create_month(
        tmp_path,
        "2020-06",
        id_column="Id",
        building_id=0,
        feature_count=2,
    )
    item = load_temporal_data(tmp_path, "2020-06")
    try:
        assert validate_temporal_data([item]) is None
        with pytest.raises(ValueError, match="Building ID column is missing"):
            validate_temporal_data([item], require_building_ids=True)
        with pytest.raises(ValueError, match="duplicate building IDs"):
            validate_temporal_data([item], id_column="Id")
    finally:
        item.close()


def test_load_validated_temporal_series_runs_complete_pipeline(tmp_path):
    """Discover, load, and validate every month in an AOI directory."""
    create_month(tmp_path, "2020-06")
    create_month(tmp_path, "2020-07", include_udm=False)

    items = load_validated_temporal_series(tmp_path)
    try:
        assert [item.period for item in items] == ["2020-06", "2020-07"]
        assert all(len(item.footprints) == 1 for item in items)
        assert [item.udm is not None for item in items] == [True, False]
    finally:
        for item in items:
            item.close()


def test_load_validated_temporal_series_closes_items_on_validation_error(
    tmp_path,
):
    """Close already-open raster resources when validation fails."""
    create_month(tmp_path, "2020-06")
    create_month(tmp_path, "2020-08")

    with pytest.raises(ValueError, match="2020-07"):
        load_validated_temporal_series(tmp_path)
