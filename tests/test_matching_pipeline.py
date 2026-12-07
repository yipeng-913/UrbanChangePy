"""Integration test with Person 1's actual monthly loader interface."""

from pathlib import Path

import geopandas as gpd
import numpy as np
import pytest
import rasterio
from rasterio.transform import from_origin
from shapely.geometry import box

from urbanchangepy.matching import analyze_building_changes
# PERSON 1 REUSE: run the existing loader, not a second custom loader.
from urbanchangepy.preprocessing.temporal import load_validated_temporal_series

CRS = "EPSG:32632"


def _write_month(root: Path, period: str, later: bool) -> None:
    """Write monthly files using Person 1's exact discovery patterns."""
    stem = f"global_monthly_{period}_mosaic_TEST"
    profile = {
        "driver": "GTiff", "width": 20, "height": 20, "count": 1,
        "dtype": "uint8", "crs": CRS,
        "transform": from_origin(500000, 5000020, 1, 1),
    }
    for folder in ("images", "labels", "UDM_masks"):
        (root / folder).mkdir(exist_ok=True)
    for path in (
        root / "images" / f"{stem}.tif",
        root / "UDM_masks" / f"{stem}_UDM.tif",
    ):
        with rasterio.open(path, "w", **profile) as dst:
            dst.write(np.zeros((20, 20), dtype=np.uint8), 1)
    first = box(500001, 5000001, 500004, 5000004)
    second = box(500010, 5000010, 500014, 5000014)
    geometries = [first, second] if later else [first]
    # Raw Id=0 is deliberately repeated; Person 1 treats it as a placeholder.
    layer = gpd.GeoDataFrame({"Id": [0] * len(geometries)},
                             geometry=geometries, crs=CRS)
    layer.to_crs("EPSG:4326").to_file(
        root / "labels" / f"{stem}_Buildings.geojson", driver="GeoJSON"
    )


def test_person_one_to_person_two(tmp_path: Path) -> None:
    """Load synthetic monthly files and produce quality-qualified changes."""
    _write_month(tmp_path, "2018_01", later=False)
    _write_month(tmp_path, "2018_02", later=True)
    months = load_validated_temporal_series(tmp_path)
    try:
        result = analyze_building_changes(months[0], months[1], target_crs=CRS)
        assert set(result["change_type"]) == {"unchanged", "new"}
        new = result.loc[result.change_type == "new"].iloc[0]
        assert new.area_change_m2 == pytest.approx(16.0, abs=1e-5)
        assert new.quality_status == "adequate"
        assert result["period_t1"].tolist() == ["2018-01", "2018-01"]
        assert result["period_t2"].tolist() == ["2018-02", "2018-02"]
        assert months[0].footprints.crs.to_epsg() == 4326
        assert not months[0].image.closed
        with pytest.raises(ValueError, match="precede"):
            analyze_building_changes(months[1], months[0], target_crs=CRS)
    finally:
        for month in months:
            month.close()
