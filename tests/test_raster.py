
"""
Unit tests for raster data loading functions.
"""

import pytest
import rasterio
from rasterio.transform import from_origin

from urbanchangepy.preprocessing.raster import (
    load_satellite_image,
    load_udm_mask,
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
