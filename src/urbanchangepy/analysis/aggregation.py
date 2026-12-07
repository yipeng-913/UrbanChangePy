"""Connect monthly change records to a fixed spatial grid."""

from typing import TYPE_CHECKING

import geopandas as gpd
import numpy as np
import pandas as pd
from shapely.geometry.base import BaseGeometry
from shapely.ops import unary_union

from .grid import require_metric_crs
from .statistics import add_indicators

if TYPE_CHECKING:
    from urbanchangepy.preprocessing.temporal import TemporalData

CHANGE_TYPES = ("new", "removed", "modified", "unchanged", "uncertain")


def attach_original_geometries(
    changes: gpd.GeoDataFrame,
    month_t1: "TemporalData",
    month_t2: "TemporalData",
) -> gpd.GeoDataFrame:
    """Recover both footprints by Person 2's nullable positional IDs.

    Args:
        changes: Output of the four-module Person 2 pipeline.
        month_t1: Original Person 1 monthly item used for matching.
        month_t2: Original Person 1 monthly item used for matching.

    Returns:
        A copy with geometry_t1 and geometry_t2 in the output CRS.
        Neither upstream module is changed; original row order is required.
    """
    # PERSON 1 REUSE: keep the original reprojection implementation.
    from urbanchangepy.preprocessing.validation import reproject_vector

    require_metric_crs(changes.crs)
    result = changes.copy()
    # PERSON 2 INTERFACE: IDs are positional, not source annotation IDs.
    for suffix, month in (("t1", month_t1), ("t2", month_t2)):
        id_col = f"id_{suffix}"
        period_col = f"period_{suffix}"
        if id_col not in result or period_col not in result:
            raise ValueError("Person 2 positional IDs and periods required")
        if not result[period_col].eq(month.period).all():
            raise ValueError("Change periods do not match source months")
        footprints = reproject_vector(month.footprints, changes.crs)
        ids = result[id_col].dropna()
        if not all(isinstance(i, (int, np.integer)) for i in ids):
            raise ValueError("Expected integer positional IDs")
        if sorted(int(i) for i in ids) != list(range(len(footprints))):
            raise ValueError("Each source footprint must occur exactly once")
        shapes = [
            None if pd.isna(i) else footprints.geometry.iloc[int(i)]
            for i in result[id_col]
        ]
        result[f"geometry_{suffix}"] = gpd.GeoSeries(
            shapes, index=result.index, crs=changes.crs
        )
    return result


def _validate_inputs(
    changes: gpd.GeoDataFrame, grid: gpd.GeoDataFrame
) -> None:
    """Validate metric CRS, geometry schema and a unique regular grid."""
    if not isinstance(changes, gpd.GeoDataFrame) or not isinstance(
        grid, gpd.GeoDataFrame
    ):
        raise TypeError("Changes and grid must be GeoDataFrames")
    crs = require_metric_crs(grid.crs)
    if crs != require_metric_crs(changes.crs):
        raise ValueError("Changes and grid must use the same CRS")
    required = {"geometry_t1", "geometry_t2", "change_type"}
    if not required.issubset(changes.columns):
        raise ValueError("Attach both original footprint geometries first")
    if not changes["change_type"].isin(CHANGE_TYPES).all():
        raise ValueError("Unsupported change type")
    if grid.empty or "grid_id" not in grid:
        raise ValueError("A nonempty grid with grid_id is required")
    if grid["grid_id"].isna().any() or not grid["grid_id"].is_unique:
        raise ValueError("Grid IDs must be unique and non-null")
    for layer in (grid.geometry, changes.geometry,
                  changes["geometry_t1"], changes["geometry_t2"]):
        if layer.crs != crs:
            raise ValueError("All geometry columns must use the grid CRS")
        for shape in layer.dropna():
            if (shape.is_empty or not shape.is_valid or shape.area <= 0
                    or shape.geom_type not in ("Polygon", "MultiPolygon")):
                raise ValueError("Expected valid positive-area polygons")
    if grid.geometry.isna().any() or changes.geometry.isna().any():
        raise ValueError("Active geometry cannot be null")
    total_area = float(grid.geometry.area.sum())
    if total_area - unary_union(grid.geometry).area > max(
        1e-8, total_area * 1e-9
    ):
        raise ValueError("Grid cells must not overlap in area")
    for a, b, label in zip(changes["geometry_t1"],
                           changes["geometry_t2"], changes["change_type"]):
        if (a is None and b is None
                or label == "new" and (a is not None or b is None)
                or label == "removed" and (a is None or b is not None)
                or label in ("modified", "unchanged")
                and (a is None or b is None)):
            raise ValueError("Change label and original geometry disagree")


def _assigned_cell(shape: BaseGeometry, grid: gpd.GeoDataFrame) -> int | None:
    """Assign one representative point to a cell, breaking boundary ties."""
    point = shape.representative_point()
    positions = grid.sindex.query(point, predicate="intersects")
    if len(positions) == 0:
        return None
    # Stable tie break prevents double counting on cell boundaries.
    return int(min(positions, key=lambda i: grid["grid_id"].iloc[i]))


def _collect_intersections(
    shape: BaseGeometry, grid: gpd.GeoDataFrame
) -> list[tuple[int, BaseGeometry]]:
    """Clip a footprint against spatial-index candidate cells."""
    pieces = []
    for i in grid.sindex.query(shape, predicate="intersects"):
        piece = shape.intersection(grid.geometry.iloc[i])
        if piece.area > 0:
            pieces.append((int(i), piece))
    return pieces


def aggregate_changes(
    changes: gpd.GeoDataFrame, grid: gpd.GeoDataFrame
) -> gpd.GeoDataFrame:
    """Aggregate a single comparison with count and area conservation.

    Counts use one representative point per footprint/event. Coverage uses
    unions of clipped original footprints, so overlaps are not counted twice.
    Uncertain events are counted separately and excluded from supported area
    change. Observed stock remains based on the input annotations.
    """
    _validate_inputs(changes, grid)
    result = grid.copy().reset_index(drop=True)
    result["cell_area_m2"] = result.geometry.area
    size = len(result)
    counts = {name: np.zeros(size, dtype=int) for name in (
        "building_count_t1", "building_count_t2",
        *(f"{kind}_count" for kind in CHANGE_TYPES),
    )}
    coverage = {"t1": [[] for _ in range(size)],
                "t2": [[] for _ in range(size)]}
    supported_delta = np.zeros(size, dtype=float)
    uncertain_intersections = np.zeros(size, dtype=int)
    for a, b, label in zip(changes["geometry_t1"],
                           changes["geometry_t2"], changes["change_type"]):
        anchor = b if b is not None else a
        pos = _assigned_cell(anchor, result)
        if pos is not None:
            counts[f"{label}_count"][pos] += 1
        affected = set()
        for suffix, shape, sign in (("t1", a, -1), ("t2", b, 1)):
            if shape is None:
                continue
            pos = _assigned_cell(shape, result)
            if pos is not None:
                counts[f"building_count_{suffix}"][pos] += 1
            for i, piece in _collect_intersections(shape, result):
                coverage[suffix][i].append(piece)
                if label in ("new", "removed", "modified"):
                    supported_delta[i] += sign * piece.area
                elif label == "uncertain":
                    affected.add(i)
        for i in affected:
            uncertain_intersections[i] += 1
    for name, values in counts.items():
        result[name] = values
    for suffix, groups in coverage.items():
        result[f"coverage_area_{suffix}_m2"] = [
            unary_union(pieces).area if pieces else 0.0 for pieces in groups
        ]
    # Signed footprint-area sum, not a union coverage change.
    result["area_change_m2"] = supported_delta
    result["uncertain_intersection_count"] = uncertain_intersections
    for name in ("period_t1", "period_t2"):
        if name in changes and not changes.empty:
            values = changes[name].unique()
            if len(values) != 1:
                raise ValueError("Aggregate one monthly comparison at a time")
            result[name] = values[0]
    return add_indicators(result)
