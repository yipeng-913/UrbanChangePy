import pytest

from urbanchangepy.analysis.grid import create_grid


def test_create_grid():
    grid = create_grid(
        bounds=(0, 0, 400, 400),
        crs="EPSG:32632",
        cell_size=100
    )

    assert len(grid) == 16

    assert grid.geometry.area.iloc[0] == pytest.approx(10000)


def test_invalid_cell_size():
    with pytest.raises(ValueError):
        create_grid(
            bounds=(0, 0, 400, 400),
            crs="EPSG:32632",
            cell_size=0
        )