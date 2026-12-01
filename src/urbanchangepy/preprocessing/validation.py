"""Validation helpers for raster and vector preprocessing data."""

from __future__ import annotations

import math

import geopandas as gpd
from geopandas import GeoDataFrame
from pyproj import CRS
from pyproj.exceptions import CRSError
from rasterio.io import DatasetReader
from rasterio.warp import transform_bounds

from urbanchangepy.preprocessing.vector import (
    check_building_ids,
    validate_geometries,
)

SpatialData = GeoDataFrame | DatasetReader


def validate_crs(
    data: SpatialData,
    expected_crs: CRS | str | int | None = None,
) -> CRS:
    """Return a dataset CRS, optionally requiring it to match an expected CRS.

    Args:
        data: A raster dataset or GeoDataFrame.
        expected_crs: Optional CRS that the dataset must use.

    Returns:
        The dataset CRS as a ``pyproj.CRS`` instance.

    Raises:
        TypeError: If ``data`` is not a raster dataset or GeoDataFrame.
        ValueError: If the dataset CRS is missing or does not match
            ``expected_crs``.
    """
    if not isinstance(data, (GeoDataFrame, DatasetReader)):
        raise TypeError("data must be a Rasterio dataset or GeoDataFrame")

    if data.crs is None:
        raise ValueError("Dataset has no CRS")

    try:
        actual_crs = CRS.from_user_input(data.crs)
    except CRSError as error:
        raise ValueError("Dataset has an invalid CRS") from error

    if expected_crs is not None:
        try:
            required_crs = CRS.from_user_input(expected_crs)
        except CRSError as error:
            raise ValueError(f"Invalid expected CRS: {expected_crs}") from error
        if actual_crs != required_crs:
            raise ValueError(
                f"CRS mismatch: expected {required_crs}, got {actual_crs}"
            )

    return actual_crs


def reproject_vector(
    footprints: GeoDataFrame,
    target_crs: CRS | str | int,
) -> GeoDataFrame:
    """Return footprints reprojected to ``target_crs`` without mutating input.

    Args:
        footprints: Vector features with a defined source CRS.
        target_crs: Destination coordinate reference system.

    Returns:
        A copy of the input GeoDataFrame in the destination CRS.

    Raises:
        TypeError: If ``footprints`` is not a GeoDataFrame.
        ValueError: If the source or target CRS is missing or invalid.
    """
    if not isinstance(footprints, GeoDataFrame):
        raise TypeError("footprints must be a GeoDataFrame")

    validate_crs(footprints)
    try:
        destination_crs = CRS.from_user_input(target_crs)
    except CRSError as error:
        raise ValueError(f"Invalid target CRS: {target_crs}") from error

    return footprints.to_crs(destination_crs).copy()


def check_spatial_overlap(first: SpatialData, second: SpatialData) -> bool:
    """Check whether raster or vector spatial extents intersect.

    Extents are transformed to the first dataset's CRS before comparison.
    Boundary contact counts as intersection.

    Args:
        first: First raster dataset or GeoDataFrame.
        second: Second raster dataset or GeoDataFrame.

    Returns:
        ``True`` if the axis-aligned spatial extents intersect, otherwise
        ``False``.

    Raises:
        TypeError: If either input is not a Rasterio dataset or GeoDataFrame.
        ValueError: If a CRS is missing, a vector dataset is empty, or an
            extent contains non-finite coordinates.
    """
    target_crs = validate_crs(first)
    validate_crs(second)
    first_bounds = _bounds_in_crs(first, target_crs)
    second_bounds = _bounds_in_crs(second, target_crs)

    first_min_x, first_min_y, first_max_x, first_max_y = first_bounds
    second_min_x, second_min_y, second_max_x, second_max_y = second_bounds
    return not (
        first_max_x < second_min_x
        or second_max_x < first_min_x
        or first_max_y < second_min_y
        or second_max_y < first_min_y
    )


def validate_raster_metadata(
    raster: DatasetReader,
    min_bands: int = 1,
    expected_crs: CRS | str | int | None = None,
) -> None:
    """Validate dimensions, band count, CRS, and geotransform of a raster.

    Args:
        raster: Open Rasterio dataset to validate.
        min_bands: Minimum number of bands required.
        expected_crs: Optional CRS that the raster must use.

    Raises:
        TypeError: If ``raster`` is not an open Rasterio dataset.
        ValueError: If dimensions, band count, CRS, or geotransform are invalid.
    """
    if not isinstance(raster, DatasetReader):
        raise TypeError("raster must be an open Rasterio dataset")
    if min_bands < 1:
        raise ValueError("min_bands must be at least 1")
    if raster.width <= 0 or raster.height <= 0:
        raise ValueError("Raster width and height must be positive")
    if raster.count < min_bands:
        raise ValueError(
            f"Raster has {raster.count} bands; at least {min_bands} required"
        )

    validate_crs(raster, expected_crs)
    transform_values = tuple(raster.transform)[:6]
    if not all(math.isfinite(value) for value in transform_values):
        raise ValueError("Raster geotransform must contain finite values")

    transform = raster.transform
    if transform.a * transform.e - transform.b * transform.d == 0:
        raise ValueError("Raster geotransform is not invertible")


def validate_vector_data(
    footprints: GeoDataFrame,
    id_column: str = "building_id",
) -> None:
    """Validate a footprint layer's CRS, geometries, and building IDs.

    Args:
        footprints: Building footprint features to validate.
        id_column: Name of the column containing building IDs.

    Raises:
        TypeError: If ``footprints`` is not a GeoDataFrame.
        ValueError: If its CRS, geometries, or building IDs are invalid.
    """
    if not isinstance(footprints, GeoDataFrame):
        raise TypeError("footprints must be a GeoDataFrame")

    validate_crs(footprints)
    validate_geometries(footprints)
    check_building_ids(footprints, id_column=id_column)


def _bounds_in_crs(
    data: SpatialData,
    target_crs: CRS,
) -> tuple[float, float, float, float]:
    """Get a dataset's bounds transformed into ``target_crs``."""
    source_crs = validate_crs(data)

    if isinstance(data, GeoDataFrame):
        if data.empty:
            raise ValueError("Cannot check the spatial extent of an empty vector")
        bounds = tuple(float(value) for value in data.total_bounds)
    elif isinstance(data, DatasetReader):
        bounds = (
            float(data.bounds.left),
            float(data.bounds.bottom),
            float(data.bounds.right),
            float(data.bounds.top),
        )
    else:
        raise TypeError("data must be a Rasterio dataset or GeoDataFrame")

    if len(bounds) != 4 or not all(math.isfinite(value) for value in bounds):
        raise ValueError("Spatial extent must contain four finite coordinates")

    if source_crs != target_crs:
        bounds = transform_bounds(
            source_crs.to_string(),
            target_crs.to_string(),
            *bounds,
            densify_pts=21,
        )
        bounds = tuple(float(value) for value in bounds)

    return bounds
