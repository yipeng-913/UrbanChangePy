"""
Raster data loading functions for UrbanChangePy.

This module provides functions to load satellite imagery
and Usable Data Masks (UDM) in GeoTIFF format.
"""

from pathlib import Path

import rasterio
from rasterio.io import DatasetReader


def _open_geotiff(file_path: str | Path) -> DatasetReader:
    """
    Open a GeoTIFF file.

    Args:
        file_path: Path to the GeoTIFF file.

    Returns:
        An open Rasterio dataset reader.

    Raises:
        FileNotFoundError: If the file does not exist.
        ValueError: If the file format is not TIFF.
    """
    path = Path(file_path)

    if not path.is_file():
        raise FileNotFoundError(f"File not found: {path}")

    if path.suffix.lower() not in (".tif", ".tiff"):
        raise ValueError(f"Unsupported file format: {path.suffix}")

    return rasterio.open(path)


def load_satellite_image(image_path: str | Path) -> DatasetReader:
    """
    Load a satellite image in GeoTIFF format.

    Args:
        image_path: Path to the satellite image.

    Returns:
        An open Rasterio dataset reader.
    """
    return _open_geotiff(image_path)


def load_udm_mask(mask_path: str | Path) -> DatasetReader:
    """
    Load a Usable Data Mask (UDM) in GeoTIFF format.

    Args:
        mask_path: Path to the UDM mask.

    Returns:
        An open Rasterio dataset reader.
    """
    return _open_geotiff(mask_path)
