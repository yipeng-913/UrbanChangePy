import geopandas as gpd
import numpy as np

from pyproj import CRS
from shapely.geometry import box


def create_grid(bounds, crs, cell_size=100):
    """Create a regular spatial grid in a metric CRS."""

    crs = CRS.from_user_input(crs)

    if not crs.is_projected:
        raise ValueError("A projected CRS is required.")

    if any(axis.unit_name != "metre" for axis in crs.axis_info):
        raise ValueError("The CRS must use metres.")

    if not np.isfinite(cell_size) or cell_size <= 0:
        raise ValueError("Cell size must be positive and finite.")

    min_x, min_y, max_x, max_y = bounds

    if not np.isfinite(bounds).all():
        raise ValueError("Bounds must be finite.")

    if min_x >= max_x or min_y >= max_y:
        raise ValueError("Invalid spatial bounds.")

    cells = []

    for x in np.arange(min_x, max_x, cell_size):
        for y in np.arange(min_y, max_y, cell_size):

            cells.append(
                box(x, y, x + cell_size, y + cell_size)
            )

    return gpd.GeoDataFrame(
        {"grid_id": range(len(cells))},
        geometry=cells,
        crs=crs
    )