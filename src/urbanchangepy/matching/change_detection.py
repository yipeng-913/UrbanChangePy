"""Classify building changes and connect the monthly preprocessing workflow."""

from datetime import date
from typing import Sequence

import geopandas as gpd
import numpy as np
import pandas as pd
from pyproj import CRS
from shapely.geometry.base import BaseGeometry

# PERSON 1 REUSE: import the actual monthly data container and validators.
from urbanchangepy.preprocessing.temporal import (
    TemporalData,
    validate_temporal_data,
)
from urbanchangepy.preprocessing.validation import reproject_vector

from .building_matching import (
    Match,
    calculate_iou,
    match_buildings,
    validate_footprints,
    validate_matches,
)
from .observation import check_observation_quality

CHANGE_COLUMNS = (
    "id_t1", "id_t2", "candidate_type", "change_type", "iou",
    "area_t1_m2", "area_t2_m2", "area_change_m2", "geometry",
)


def _change_record(
    i: int | None,
    j: int | None,
    a: BaseGeometry | None,
    b: BaseGeometry | None,
    label: str,
    score: float = np.nan,
) -> dict[str, object]:
    """Create a change row from the available T1 and T2 geometries."""
    area_t1 = 0.0 if a is None else float(a.area)
    area_t2 = 0.0 if b is None else float(b.area)
    return {
        "id_t1": i,
        "id_t2": j,
        "candidate_type": label,
        "change_type": label,
        "iou": score,
        "area_t1_m2": area_t1,
        "area_t2_m2": area_t2,
        "area_change_m2": area_t2 - area_t1,
        "geometry": b if b is not None else a,
    }


def detect_changes(
    t1: gpd.GeoDataFrame,
    t2: gpd.GeoDataFrame,
    matches: Sequence[Match],
    unchanged_iou: float = 0.95,
    area_tolerance: float = 0.05,
) -> gpd.GeoDataFrame:
    """Classify matched and unmatched polygons before observation checks.

    Args:
        t1: Earlier footprint layer in a metric CRS.
        t2: Later footprint layer in the same CRS.
        matches: One-to-one positional match triples.
        unchanged_iou: Minimum IoU for an unchanged candidate.
        area_tolerance: Maximum relative area difference for unchanged.

    Returns:
        A GeoDataFrame of preliminary changes. Unmatched areas of zero
        represent annotation absence until the UDM check is performed.
        IDs are local row positions, not persistent building identifiers.
    """
    validate_footprints(t1, t2)
    validate_matches(matches, len(t1), len(t2))
    if not 0 < unchanged_iou <= 1 or not 0 <= area_tolerance <= 1:
        raise ValueError("Invalid change classification thresholds")

    records = []
    used_t1: set[int] = set()
    used_t2: set[int] = set()
    for i, j, _ in matches:
        a = t1.geometry.iloc[i]
        b = t2.geometry.iloc[j]
        score = calculate_iou(a, b)
        relative_change = abs(b.area - a.area) / a.area
        # PERSON 2: allow small annotation differences in matched polygons.
        if score >= unchanged_iou and relative_change <= area_tolerance:
            label = "unchanged"
        else:
            label = "modified"
        records.append(_change_record(i, j, a, b, label, score))
        used_t1.add(i)
        used_t2.add(j)

    for i, a in enumerate(t1.geometry):
        if i not in used_t1:
            records.append(_change_record(i, None, a, None, "removed"))
    for j, b in enumerate(t2.geometry):
        if j not in used_t2:
            records.append(_change_record(None, j, None, b, "new"))

    changes = gpd.GeoDataFrame(
        records, columns=CHANGE_COLUMNS, geometry="geometry", crs=t1.crs
    )
    for column in ("id_t1", "id_t2"):
        changes[column] = pd.array(changes[column], dtype="Int64")
    for column in ("iou", "area_t1_m2", "area_t2_m2", "area_change_m2"):
        changes[column] = changes[column].astype(float)
    return changes


def analyze_building_changes(
    month_t1: TemporalData,
    month_t2: TemporalData,
    *,
    target_crs: CRS | str | int | None = None,
    iou_threshold: float = 0.5,
    unchanged_iou: float = 0.95,
    area_tolerance: float = 0.05,
    min_usable_fraction: float = 0.8,
) -> gpd.GeoDataFrame:
    """Compare two monthly items from the same AOI using Person 1's API.

    Args:
        month_t1: Earlier TemporalData returned by preprocessing.
        month_t2: Later TemporalData from the same AOI.
        target_crs: Shared metric CRS, or estimate UTM from T1.
        iou_threshold: Minimum IoU for matching.
        unchanged_iou: Minimum IoU for unchanged classification.
        area_tolerance: Maximum relative area difference for unchanged.
        min_usable_fraction: Minimum usable pixel fraction in both months.

    Returns:
        A GeoDataFrame containing classifications, areas, observation
        quality, and both periods. Open rasters remain owned by the caller.
    """
    # PERSON 1 INTERFACE: use TemporalData without redefining it.
    if not isinstance(month_t1, TemporalData) or not isinstance(
        month_t2, TemporalData
    ):
        raise TypeError("Both months must be TemporalData objects")
    if date.fromisoformat(f"{month_t1.period}-01") >= date.fromisoformat(
        f"{month_t2.period}-01"
    ):
        raise ValueError("T1 must precede T2")
    if not iou_threshold <= unchanged_iou:
        raise ValueError("Unchanged IoU must be at least matching IoU")

    # PERSON 1 REUSE: check CRS, geometry, monthly grids and optional UDMs.
    # Non-adjacent months are allowed; missing UDMs remain optional.
    validate_temporal_data(
        [month_t1, month_t2], require_contiguous=False
    )

    # PERSON 1 INTERFACE: vector CRS may differ from the raster CRS.
    if target_crs is None:
        target_crs = month_t1.footprints.estimate_utm_crs()
    # PERSON 1 REUSE: reproject_vector returns a copy, preserving inputs.
    t1 = reproject_vector(month_t1.footprints, target_crs)
    t2 = reproject_vector(month_t2.footprints, target_crs)

    # PERSON 2: spatial matching, preliminary classification and UDM checks.
    matches = match_buildings(t1, t2, iou_threshold)
    changes = detect_changes(t1, t2, matches, unchanged_iou, area_tolerance)
    changes = check_observation_quality(
        changes, t1, t2, month_t1.udm, month_t2.udm, min_usable_fraction
    )
    # PERSON 1 INTERFACE: preserve the loader's normalized YYYY-MM periods.
    changes["period_t1"] = month_t1.period
    changes["period_t2"] = month_t2.period
    return changes
