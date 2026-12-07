"""Test the original grid interface and the optional AOI clipping."""

import pytest
from shapely.geometry import box

from urbanchangepy.analysis.grid import create_grid


def test_original_grid_contract() -> None:
    """Keep the original 400 by 400 metre grid behavior."""
    grid = create_grid((0, 0, 400, 400), "EPSG:32632", 100)
    assert len(grid) == 16
    assert grid.geometry.area.eq(10000).all()
    assert grid["grid_id"].tolist() == list(range(16))


def test_clipped_grid() -> None:
    """Clip partial edge cells and preserve true study area."""
    area = box(0, 0, 150, 100)
    grid = create_grid(area.bounds, 32632, 100, study_area=area)
    assert grid["cell_area_m2"].tolist() == [10000, 5000]


def test_invalid_grid() -> None:
    """Reject geographic CRS, bad size and reversed bounds."""
    with pytest.raises(ValueError):
        create_grid((0, 0, 100, 100), 4326)
    with pytest.raises(ValueError):
        create_grid((0, 0, 100, 100), 32632, 0)
    with pytest.raises(ValueError):
        create_grid((100, 0, 0, 100), 32632)
