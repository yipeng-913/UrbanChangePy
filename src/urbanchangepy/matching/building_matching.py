"""Polygon IoU, spatial candidate search and greedy building matching."""

import math
from numbers import Integral
from typing import Sequence

from geopandas import GeoDataFrame
from shapely.geometry.base import BaseGeometry

# PERSON 1 REUSE: use the existing CRS and geometry validators.
from urbanchangepy.preprocessing.validation import validate_crs
from urbanchangepy.preprocessing.vector import validate_geometries

Match = tuple[int, int, float]


def _validate_polygon(geometry: BaseGeometry) -> None:
    """Require a valid, non-empty polygon with positive finite area."""
    if not isinstance(geometry, BaseGeometry):
        raise TypeError("Geometry must be a Shapely geometry")
    if (
        geometry.geom_type not in ("Polygon", "MultiPolygon")
        or geometry.is_empty
        or not geometry.is_valid
        or not math.isfinite(geometry.area)
        or geometry.area <= 0
    ):
        raise ValueError("Footprints must be valid positive-area polygons")


def validate_footprints(t1: GeoDataFrame, t2: GeoDataFrame) -> None:
    """Validate two footprint layers in the same metre-based projected CRS.

    Empty layers are allowed by this low-level matching interface. Building
    IDs are not needed because matching uses geometry, not annotation IDs.
    """
    # PERSON 1 REUSE: validate_crs also checks the input type and missing CRS.
    crs = validate_crs(t1)
    validate_crs(t2, expected_crs=crs)
    axes = crs.axis_info[:2]
    # PERSON 1 INTERFACE: area calculations require a metric projection.
    if (
        not crs.is_projected
        or len(axes) != 2
        or any(axis.unit_conversion_factor != 1.0 for axis in axes)
    ):
        raise ValueError("A metre-based projected CRS is required")

    for footprints in (t1, t2):
        # PERSON 1 REUSE: missing, empty and invalid geometry checks.
        validate_geometries(footprints)
        # PERSON 2: additional footprint-specific constraints.
        if not footprints.geom_type.isin(["Polygon", "MultiPolygon"]).all():
            raise ValueError("Footprints must be polygons")
        if not all(math.isfinite(a) and a > 0 for a in footprints.area):
            raise ValueError("Footprints must have positive finite area")


def calculate_iou(a: BaseGeometry, b: BaseGeometry) -> float:
    """Return polygon intersection area divided by union area.

    Args:
        a: First valid polygon or multipolygon.
        b: Second valid polygon in the same coordinate system.

    Returns:
        IoU between zero (disjoint) and one (identical).
    """
    _validate_polygon(a)
    _validate_polygon(b)
    intersection = a.intersection(b).area
    union = a.area + b.area - intersection
    if not math.isfinite(union) or union <= 0:
        raise ValueError("Polygon union must have positive finite area")
    # Overlay roundoff can make the intersection slightly larger than the union.
    return min(float(intersection / union), 1.0)


def find_candidates(
    t1: GeoDataFrame,
    t2: GeoDataFrame,
) -> list[tuple[int, int]]:
    """Return intersecting footprint pairs as zero-based row positions.

    Both layers must have the same metric CRS. Spatial-index results refer
    to positions, not DataFrame index labels or SpaceNet building IDs.
    """
    validate_footprints(t1, t2)
    if t1.empty or t2.empty:
        return []

    # PERSON 2: use a spatial index to avoid all-pairs geometry comparisons.
    spatial_index = t2.sindex
    candidates = []
    for i, geometry in enumerate(t1.geometry):
        positions = spatial_index.query(geometry, predicate="intersects")
        candidates.extend((i, int(j)) for j in positions)
    return candidates


def match_buildings(
    t1: GeoDataFrame,
    t2: GeoDataFrame,
    iou_threshold: float = 0.5,
) -> list[Match]:
    """Return one-to-one (T1 position, T2 position, IoU) matches.

    Candidates with IoU below the threshold are excluded. The greedy
    algorithm chooses the highest remaining score first, with positional
    tie-breaking for reproducibility. It is not a global optimizer.
    """
    if not 0 < iou_threshold <= 1:
        raise ValueError("IoU threshold must be in (0, 1]")

    scored = []
    for i, j in find_candidates(t1, t2):
        score = calculate_iou(t1.geometry.iloc[i], t2.geometry.iloc[j])
        if score >= iou_threshold:
            scored.append((i, j, score))

    # PERSON 2: greedily assign each building at most once.
    scored.sort(key=lambda match: (-match[2], match[0], match[1]))
    used_t1: set[int] = set()
    used_t2: set[int] = set()
    matches: list[Match] = []
    for i, j, score in scored:
        if i not in used_t1 and j not in used_t2:
            matches.append((i, j, score))
            used_t1.add(i)
            used_t2.add(j)
    return matches


def validate_matches(
    matches: Sequence[Match],
    n1: int,
    n2: int,
) -> None:
    """Reject non-integer positions, invalid scores or repeated assignments.

    Args:
        matches: Positional match triples returned by the matcher.
        n1: Number of rows at T1.
        n2: Number of rows at T2.
    """
    used_t1: set[int] = set()
    used_t2: set[int] = set()
    for i, j, score in matches:
        if (
            isinstance(i, bool) or isinstance(j, bool)
            or not isinstance(i, Integral) or not isinstance(j, Integral)
            or not 0 <= i < n1 or not 0 <= j < n2
            or not 0 <= score <= 1
        ):
            raise ValueError("Invalid match position or IoU score")
        if i in used_t1 or j in used_t2:
            raise ValueError("Matches must be one-to-one")
        used_t1.add(i)
        used_t2.add(j)
