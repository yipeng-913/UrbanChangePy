"""Generate a fixed metric grid for spatial and temporal comparisons."""

from collections.abc import Sequence

import geopandas as gpd
import numpy as np
from pyproj import CRS
from shapely.geometry import box
from shapely.geometry.base import BaseGeometry


def require_metric_crs(crs: CRS | str | int) -> CRS:
    """Return a projected CRS whose horizontal axes use metres."""
    result = CRS.from_user_input(crs)
    axes = result.axis_info[:2]
    if not result.is_projected or len(axes) != 2 or any(
        axis.unit_conversion_factor != 1.0 for axis in axes
    ):
        raise ValueError("A metre-based projected CRS is required")
    return result


def create_grid(
    bounds: Sequence[float],
    crs: CRS | str | int,
    cell_size: float = 100,
    *,
    study_area: BaseGeometry | None = None,
) -> gpd.GeoDataFrame:
    """Create square cells, optionally clipped to a metric study polygon.

    Args:
        bounds: Minimum x, minimum y, maximum x, maximum y.
        crs: Projected metre-based coordinate reference system.
        cell_size: Square side length in metres.
        study_area: Optional polygon in the same CRS for edge clipping.

    Returns:
        A GeoDataFrame with stable grid_id, cell_area_m2 and geometry.
        Without clipping, edge squares retain their full nominal size.
    """
    # PERSON 3 REUSE: preserve the original grid.py public signature,
    # x-major iteration order and full-square default behavior.
    crs = require_metric_crs(crs)
    if len(bounds) != 4 or not np.isfinite(bounds).all():
        raise ValueError("Bounds must contain four finite values")
    if not np.isfinite(cell_size) or cell_size <= 0:
        raise ValueError("Cell size must be positive and finite")
    min_x, min_y, max_x, max_y = bounds
    if min_x >= max_x or min_y >= max_y:
        raise ValueError("Invalid spatial bounds")
    if study_area is not None and (
        study_area.is_empty or not study_area.is_valid
        or study_area.geom_type not in ("Polygon", "MultiPolygon")
        or study_area.area <= 0
    ):
        raise ValueError("Study area must be a valid positive-area polygon")

    cells = []
    for x in np.arange(min_x, max_x, cell_size):
        for y in np.arange(min_y, max_y, cell_size):
            cell = box(x, y, x + cell_size, y + cell_size)
            if study_area is not None:
                cell = cell.intersection(study_area)
            if cell.area > 0:
                cells.append(cell)
    if not cells:
        raise ValueError("No grid cells intersect the study area")
    grid = gpd.GeoDataFrame(
        {"grid_id": range(len(cells))}, geometry=cells, crs=crs
    )
    grid["cell_area_m2"] = grid.geometry.area
    return grid
