
"""
Unit tests for raster data loading functions.
"""

import pytest
import rasterio
import numpy as np
from rasterio.transform import from_origin

from urbanchangepy.preprocessing.raster import (
    check_udm_alignment,
    inspect_udm,
    load_satellite_image,
    load_udm_mask,
    usable_pixel_mask,
)


def create_test_raster(file_path, count=4):
    """
    Create a small GeoTIFF file for testing.

    Args:
        file_path: Path where the test raster will be created.
        count: Number of raster bands.
    """
    with rasterio.open(
        file_path,
        "w",
        driver="GTiff",
        width=10,
        height=10,
        count=count,
        dtype="uint8",
        crs="EPSG:3857",
        transform=from_origin(0, 100, 10, 10),
    ):
        pass


def create_array_raster(file_path, data, crs="EPSG:3857", transform=None):
    """Write array data and georeferencing to a test GeoTIFF."""
    array = np.asarray(data, dtype="uint8")
    if array.ndim == 2:
        array = array[np.newaxis, :, :]
    if transform is None:
        transform = from_origin(0, 100, 10, 10)

    with rasterio.open(
        file_path,
        "w",
        driver="GTiff",
        width=array.shape[2],
        height=array.shape[1],
        count=array.shape[0],
        dtype="uint8",
        crs=crs,
        transform=transform,
    ) as dataset:
        dataset.write(array)


def test_load_satellite_image(tmp_path):
    """Test loading a valid satellite image."""

    image_path = tmp_path / "test_image.tif"
    create_test_raster(image_path, count=4)

    with load_satellite_image(image_path) as src:
        assert src.crs.to_string() == "EPSG:3857"
        assert src.width == 10
        assert src.height == 10
        assert src.count == 4


def test_load_udm_mask(tmp_path):
    """Test loading a valid UDM mask."""

    mask_path = tmp_path / "test_udm.tif"
    create_test_raster(mask_path, count=1)

    with load_udm_mask(mask_path) as src:
        assert src.crs.to_string() == "EPSG:3857"
        assert src.width == 10
        assert src.height == 10
        assert src.count == 1


def test_missing_image():
    """Test handling of a missing image file."""

    with pytest.raises(FileNotFoundError):
        load_satellite_image("nonexistent.tif")


def test_unsupported_format(tmp_path):
    """Test handling of an unsupported file format."""

    file_path = tmp_path / "test.txt"
    file_path.write_text("test")

    with pytest.raises(ValueError):
        load_satellite_image(file_path)


def test_inspect_udm_reports_metadata_and_pixel_values(tmp_path):
    """Inspect dimensions, bands, georeferencing, and observed values."""
    udm_path = tmp_path / "udm.tif"
    create_array_raster(udm_path, [[0, 255], [1, 0]])

    with load_udm_mask(udm_path) as udm:
        metadata = inspect_udm(udm)

    assert metadata.width == 2
    assert metadata.height == 2
    assert metadata.count == 1
    assert metadata.dtypes == ("uint8",)
    assert metadata.crs == "EPSG:3857"
    assert metadata.bounds == (0.0, 80.0, 20.0, 100.0)
    assert metadata.unique_values_by_band == ((0, 1, 255),)


def test_check_udm_alignment_accepts_equal_grid(tmp_path):
    """Accept UDM and image datasets sharing one grid."""
    udm_path = tmp_path / "udm.tif"
    image_path = tmp_path / "image.tif"
    create_array_raster(udm_path, [[0, 255], [0, 0]])
    create_array_raster(image_path, np.zeros((4, 2, 2), dtype="uint8"))

    with rasterio.open(udm_path) as udm, rasterio.open(image_path) as image:
        assert check_udm_alignment(udm, image) is None


def test_check_udm_alignment_rejects_crs_dimensions_and_transform(tmp_path):
    """Reject mismatched coordinate systems, shapes, or pixel grids."""
    udm_path = tmp_path / "udm.tif"
    create_array_raster(udm_path, [[0, 255], [0, 0]])
    crs_path = tmp_path / "different_crs.tif"
    create_array_raster(crs_path, np.zeros((4, 2, 2)), crs="EPSG:4326")
    size_path = tmp_path / "different_size.tif"
    create_array_raster(size_path, np.zeros((4, 3, 2)))
    transform_path = tmp_path / "different_transform.tif"
    create_array_raster(
        transform_path,
        np.zeros((4, 2, 2)),
        transform=from_origin(10, 100, 10, 10),
    )

    with rasterio.open(udm_path) as udm:
        with rasterio.open(crs_path) as image:
            with pytest.raises(ValueError, match="CRS mismatch"):
                check_udm_alignment(udm, image)
        with rasterio.open(size_path) as image:
            with pytest.raises(ValueError, match="dimensions differ"):
                check_udm_alignment(udm, image)
        with rasterio.open(transform_path) as image:
            with pytest.raises(ValueError, match="pixel grids"):
                check_udm_alignment(udm, image)


def test_usable_pixel_mask_decodes_bitwise_udm_flags(tmp_path):
    """Treat zero flags as usable and every nonzero flag as unusable."""
    udm_path = tmp_path / "udm.tif"
    create_array_raster(udm_path, [[0, 1, 255]])

    with load_udm_mask(udm_path) as udm:
        mask = usable_pixel_mask(udm)

    np.testing.assert_array_equal(mask, [[True, False, False]])


def test_usable_pixel_mask_rejects_unrecognized_band_layout(tmp_path):
    """Require the single-band layout found in the SpaceNet 7 sample."""
    udm_path = tmp_path / "multiband_udm.tif"
    create_array_raster(udm_path, np.zeros((2, 2, 2), dtype="uint8"))

    with rasterio.open(udm_path) as udm:
        with pytest.raises(ValueError, match="one uint8 bitmask band"):
            usable_pixel_mask(udm)
