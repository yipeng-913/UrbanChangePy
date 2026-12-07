"""Synthetic GeoTIFF tests for UDM quality and uncertain classification."""

from pathlib import Path

import geopandas as gpd
import numpy as np
import pandas as pd
import pytest
import rasterio
from rasterio.transform import from_origin
from shapely.geometry import box

from urbanchangepy.matching import (
    calculate_usable_fraction,
    check_observation_quality,
    detect_changes,
    match_buildings,
)
# PERSON 1 REUSE: exercise the same UDM loading interface as production.
from urbanchangepy.preprocessing.raster import load_udm_mask

CRS = "EPSG:32632"


def _write_udm(path: Path, values: np.ndarray) -> None:
    """Create a georeferenced single-band uint8 mask for tests."""
    with rasterio.open(
        path, "w", driver="GTiff", height=4, width=4, count=1,
        dtype="uint8", crs=CRS, transform=from_origin(0, 4, 1, 1),
    ) as dst:
        dst.write(values, 1)


def test_usable_fraction(tmp_path: Path) -> None:
    """Check pixel fractions, missing masks and out-of-raster polygons."""
    path = tmp_path / "udm.tif"
    values = np.zeros((4, 4), dtype=np.uint8)
    values[0, 0] = 4
    _write_udm(path, values)
    with load_udm_mask(path) as udm:
        assert calculate_usable_fraction(
            box(0, 2, 2, 4), CRS, udm
        ) == pytest.approx(0.75)
        assert calculate_usable_fraction(box(-1, 2, 2, 4), CRS, udm) is None
        assert calculate_usable_fraction(
            box(0.01, 0.01, 0.1, 0.1), CRS, udm
        ) is None
    assert calculate_usable_fraction(box(0, 0, 1, 1), CRS, None) is None


def test_quality_and_missing_area(tmp_path: Path) -> None:
    """Preserve a removal candidate with clear masks, otherwise downgrade."""
    good = tmp_path / "good.tif"
    bad = tmp_path / "bad.tif"
    _write_udm(good, np.zeros((4, 4), dtype=np.uint8))
    _write_udm(bad, np.ones((4, 4), dtype=np.uint8))
    t1 = gpd.GeoDataFrame(geometry=[box(0, 2, 2, 4)], crs=CRS)
    t2 = gpd.GeoDataFrame(geometry=[], crs=CRS)
    changes = detect_changes(t1, t2, match_buildings(t1, t2))
    with load_udm_mask(good) as a, load_udm_mask(bad) as b:
        clear = check_observation_quality(changes, t1, t2, a, a)
        low = check_observation_quality(changes, t1, t2, a, b)
        unknown = check_observation_quality(changes, t1, t2, a, None)
    assert clear.iloc[0].change_type == "removed"
    assert clear.iloc[0].area_change_m2 == -4.0
    for result, quality in ((low, "low"), (unknown, "unknown")):
        assert result.iloc[0].change_type == "uncertain"
        assert result.iloc[0].quality_status == quality
        assert pd.isna(result.iloc[0].area_t2_m2)
        assert pd.isna(result.iloc[0].area_change_m2)
    assert changes.iloc[0].change_type == "removed"


def test_modified_union(tmp_path: Path) -> None:
    """Check the union of both footprints, not only the later polygon."""
    good = tmp_path / "good.tif"
    bad = tmp_path / "bad.tif"
    _write_udm(good, np.zeros((4, 4), dtype=np.uint8))
    values = np.zeros((4, 4), dtype=np.uint8)
    values[:, 0] = 1
    _write_udm(bad, values)
    t1 = gpd.GeoDataFrame(geometry=[box(0, 0, 3, 4)], crs=CRS)
    t2 = gpd.GeoDataFrame(geometry=[box(1, 0, 3, 4)], crs=CRS)
    changes = detect_changes(t1, t2, match_buildings(t1, t2))
    with load_udm_mask(good) as a, load_udm_mask(bad) as b:
        result = check_observation_quality(changes, t1, t2, a, b)
    assert result.iloc[0].candidate_type == "modified"
    assert result.iloc[0].usable_fraction_t2 == pytest.approx(2 / 3)
    assert result.iloc[0].change_type == "uncertain"
