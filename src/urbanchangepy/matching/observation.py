"""Qualify proposed building changes using the monthly UDM raster masks."""

import geopandas as gpd
import numpy as np
import pandas as pd
from pyproj import CRS
from rasterio.errors import WindowError
from rasterio.features import geometry_mask, geometry_window
from rasterio.io import DatasetReader
from shapely.geometry import Polygon, mapping
from shapely.geometry.base import BaseGeometry

# PERSON 1 REUSE: decode the UDM and use existing CRS/reprojection utilities.
from urbanchangepy.preprocessing.raster import usable_pixel_mask
from urbanchangepy.preprocessing.validation import (
    reproject_vector,
    validate_crs,
)


def _fraction_in_raster_crs(
    geometry: BaseGeometry,
    udm: DatasetReader,
    usable: np.ndarray,
) -> float | None:
    """Measure usable pixel centres in a polygon already in the raster CRS.

    Return None for incomplete coverage or footprints without pixel centres.
    """
    # PERSON 2: use all four transformed raster corners, even if rotated.
    corners = [
        udm.transform * point
        for point in ((0, 0), (udm.width, 0), (udm.width, udm.height),
                      (0, udm.height))
    ]
    if not Polygon(corners).covers(geometry):
        return None
    try:
        window = geometry_window(udm, [mapping(geometry)])
    except WindowError:
        return None

    row = int(window.row_off)
    col = int(window.col_off)
    height = int(window.height)
    width = int(window.width)
    inside = geometry_mask(
        [mapping(geometry)],
        out_shape=(height, width),
        transform=udm.window_transform(window),
        invert=True,
        all_touched=False,
    )
    if not inside.any():
        return None
    return float(usable[row:row + height, col:col + width][inside].mean())


def calculate_usable_fraction(
    geometry: BaseGeometry,
    geometry_crs: CRS | str | int,
    udm: DatasetReader | None,
) -> float | None:
    """Return the fraction of usable pixel centres inside one footprint.

    Args:
        geometry: Valid polygon or multipolygon in geometry_crs.
        geometry_crs: CRS of the input footprint.
        udm: Open monthly UDM reader, or None if absent.

    Returns:
        A number between zero and one, or None if coverage is unknown.
    """
    if not isinstance(geometry, BaseGeometry):
        raise TypeError("Geometry must be a Shapely geometry")
    if (
        geometry.is_empty or not geometry.is_valid
        or geometry.geom_type not in ("Polygon", "MultiPolygon")
        or geometry.area <= 0
    ):
        raise ValueError("A valid positive-area footprint is required")
    if geometry_crs is None:
        raise ValueError("Geometry CRS is required")
    if udm is None:
        return None

    # PERSON 1 REUSE: keep UDM decoding (0 = usable) in raster.py.
    raster_crs = validate_crs(udm)
    usable = usable_pixel_mask(udm)
    layer = gpd.GeoDataFrame(geometry=[geometry], crs=geometry_crs)
    # PERSON 1 REUSE: transform the vector to the raster's own CRS.
    projected = reproject_vector(layer, raster_crs)
    return _fraction_in_raster_crs(projected.geometry.iloc[0], udm, usable)


def _observation_fractions(
    regions: gpd.GeoDataFrame,
    udm: DatasetReader | None,
) -> list[float | None]:
    """Decode one mask and project all observation regions in a batch."""
    if udm is None or regions.empty:
        return [None] * len(regions)
    # PERSON 1 REUSE: decode each mask once per comparison, not per building.
    raster_crs = validate_crs(udm)
    usable = usable_pixel_mask(udm)
    projected = reproject_vector(regions, raster_crs)
    return [
        _fraction_in_raster_crs(shape, udm, usable)
        for shape in projected.geometry
    ]


def _footprint_at(
    footprints: gpd.GeoDataFrame,
    position: object,
) -> BaseGeometry | None:
    """Resolve a nullable positional ID from the change table."""
    if pd.isna(position):
        return None
    if isinstance(position, (bool, np.bool_)) or not isinstance(
        position, (int, np.integer)
    ):
        raise ValueError("Footprint position must be an integer")
    if not 0 <= position < len(footprints):
        raise ValueError("Footprint position is out of range")
    return footprints.geometry.iloc[int(position)]


def check_observation_quality(
    changes: gpd.GeoDataFrame,
    t1: gpd.GeoDataFrame,
    t2: gpd.GeoDataFrame,
    udm_t1: DatasetReader | None,
    udm_t2: DatasetReader | None,
    min_usable_fraction: float = 0.8,
) -> gpd.GeoDataFrame:
    """Check new, removed and modified candidates against both monthly UDMs.

    Args:
        changes: Preliminary GeoDataFrame from detect_changes.
        t1: Earlier footprint layer used to generate changes.
        t2: Later footprint layer used to generate changes.
        udm_t1: Earlier UDM, or None if unavailable.
        udm_t2: Later UDM, or None if unavailable.
        min_usable_fraction: Required usable fraction in each month.

    Returns:
        A copy with quality fields and final change_type. Uncertain changes
        have unknown area change. Unchanged matches are not UDM-verified.
    """
    if not 0 < min_usable_fraction <= 1:
        raise ValueError("Usable fraction threshold must be in (0, 1]")
    crs = validate_crs(changes)
    validate_crs(t1, expected_crs=crs)
    validate_crs(t2, expected_crs=crs)
    required = {
        "id_t1", "id_t2", "candidate_type", "change_type",
        "area_t1_m2", "area_t2_m2", "area_change_m2",
    }
    if not required.issubset(changes.columns):
        raise ValueError("Changes must contain the detect_changes schema")
    if not changes["candidate_type"].isin(
        ["unchanged", "modified", "new", "removed"]
    ).all():
        raise ValueError("Unsupported preliminary change type")

    result = changes.copy().reset_index(drop=True)
    result["usable_fraction_t1"] = np.nan
    result["usable_fraction_t2"] = np.nan
    result["quality_status"] = "not_checked"

    rows = []
    regions = []
    for index, row in result.iterrows():
        if row["candidate_type"] == "unchanged":
            continue
        a = _footprint_at(t1, result.at[index, "id_t1"])
        b = _footprint_at(t2, result.at[index, "id_t2"])
        label = row["candidate_type"]
        if (
            (label == "new" and (a is not None or b is None))
            or (label == "removed" and (a is None or b is not None))
            or (label == "modified" and (a is None or b is None))
        ):
            raise ValueError("Change type is inconsistent with footprint IDs")
        # PERSON 2: assess the same region at both times; union for modified.
        region = b if a is None else a if b is None else a.union(b)
        rows.append(index)
        regions.append(region)

    observation_regions = gpd.GeoDataFrame(geometry=regions, crs=crs)
    fractions_t1 = _observation_fractions(observation_regions, udm_t1)
    fractions_t2 = _observation_fractions(observation_regions, udm_t2)
    for index, fraction_t1, fraction_t2 in zip(
        rows, fractions_t1, fractions_t2
    ):
        result.at[index, "usable_fraction_t1"] = fraction_t1
        result.at[index, "usable_fraction_t2"] = fraction_t2
        if fraction_t1 is None or fraction_t2 is None:
            quality = "unknown"
        elif min(fraction_t1, fraction_t2) < min_usable_fraction:
            quality = "low"
        else:
            quality = "adequate"
        result.at[index, "quality_status"] = quality
        if quality != "adequate":
            result.at[index, "change_type"] = "uncertain"
            # Unobserved absence is not a measured zero area.
            if pd.isna(result.at[index, "id_t1"]):
                result.at[index, "area_t1_m2"] = np.nan
            if pd.isna(result.at[index, "id_t2"]):
                result.at[index, "area_t2_m2"] = np.nan
            result.at[index, "area_change_m2"] = np.nan
    return result
