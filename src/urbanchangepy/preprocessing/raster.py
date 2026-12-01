"""
Raster data loading functions for UrbanChangePy.

This module provides functions to load satellite imagery
and Usable Data Masks (UDM) in GeoTIFF format.
"""

from dataclasses import dataclass
from pathlib import Path

import numpy as np
import rasterio
from rasterio.io import DatasetReader

from urbanchangepy.preprocessing.validation import validate_crs


@dataclass(frozen=True)
class UDMMetadata:
    """Summary of an open UDM raster and its observed per-band values."""

    width: int
    height: int
    count: int
    dtypes: tuple[str, ...]
    crs: str | None
    transform: tuple[float, ...]
    bounds: tuple[float, float, float, float]
    unique_values_by_band: tuple[tuple[int | float, ...], ...]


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


def inspect_udm(udm: DatasetReader) -> UDMMetadata:
    """Return raster metadata and observed unique pixel values for each band.

    Args:
        udm: Open UDM raster to inspect.

    Returns:
        A summary of dimensions, bands, CRS, transform, bounds, and pixel values.

    Raises:
        TypeError: If ``udm`` is not an open Rasterio dataset.
    """
    if not isinstance(udm, DatasetReader):
        raise TypeError("udm must be an open Rasterio dataset")

    unique_values = tuple(
        tuple(value.item() for value in np.unique(udm.read(band)))
        for band in range(1, udm.count + 1)
    )
    return UDMMetadata(
        width=udm.width,
        height=udm.height,
        count=udm.count,
        dtypes=tuple(udm.dtypes),
        crs=None if udm.crs is None else udm.crs.to_string(),
        transform=tuple(float(value) for value in tuple(udm.transform)[:6]),
        bounds=(
            float(udm.bounds.left),
            float(udm.bounds.bottom),
            float(udm.bounds.right),
            float(udm.bounds.top),
        ),
        unique_values_by_band=unique_values,
    )


def check_udm_alignment(udm: DatasetReader, image: DatasetReader) -> None:
    """Require a UDM and image to share CRS, dimensions, and pixel grid.

    Args:
        udm: Open UDM raster.
        image: Open satellite image raster.

    Raises:
        TypeError: If either input is not an open Rasterio dataset.
        ValueError: If CRS, dimensions, or geotransforms do not match.
    """
    if not isinstance(udm, DatasetReader) or not isinstance(image, DatasetReader):
        raise TypeError("udm and image must be open Rasterio datasets")

    image_crs = validate_crs(image)
    validate_crs(udm, expected_crs=image_crs)

    if (udm.width, udm.height) != (image.width, image.height):
        raise ValueError(
            "UDM and image dimensions differ: "
            f"{udm.width}x{udm.height} vs {image.width}x{image.height}"
        )
    if not udm.transform.almost_equals(image.transform):
        raise ValueError("UDM and image pixel grids are not aligned")


def usable_pixel_mask(udm: DatasetReader) -> np.ndarray:
    """Return a boolean mask for usable pixels in a SpaceNet 7 UDM.

    The inspected SpaceNet 7 sample uses one ``uint8`` UDM band with bitwise
    unusable flags: zero means no unusable flag is set, and any nonzero value
    marks a pixel as unusable.

    Args:
        udm: Open single-band SpaceNet 7 UDM raster.

    Returns:
        A two-dimensional boolean array where ``True`` denotes a usable pixel.

    Raises:
        TypeError: If ``udm`` is not an open Rasterio dataset.
        ValueError: If the UDM is not the inspected single-band ``uint8`` format.
    """
    if not isinstance(udm, DatasetReader):
        raise TypeError("udm must be an open Rasterio dataset")
    if udm.count != 1 or udm.dtypes[0] != "uint8":
        raise ValueError(
            "Unsupported UDM format: expected one uint8 bitmask band, "
            f"got {udm.count} band(s) with dtypes {udm.dtypes}"
        )

    return udm.read(1) == 0
