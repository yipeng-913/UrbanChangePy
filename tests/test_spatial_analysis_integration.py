"""Verify the complete workflow when upstream modules are installed."""

from pathlib import Path

import geopandas as gpd
import numpy as np
import pytest
import rasterio
from rasterio.transform import from_origin
from shapely.geometry import box

from urbanchangepy.analysis import (
    aggregate_changes,
    attach_original_geometries,
    calculate_monthly_statistics,
    create_grid,
)


def test_three_person_pipeline(tmp_path: Path) -> None:
    """Create monthly files and exercise the real upstream interfaces."""
    temporal = pytest.importorskip("urbanchangepy.preprocessing.temporal")
    matching = pytest.importorskip("urbanchangepy.matching")
    if not hasattr(matching, "analyze_building_changes"):
        pytest.skip("Install the four-module Person 2 version first")
    for directory in ("images", "labels", "UDM_masks"):
        (tmp_path / directory).mkdir()
    for month in (1, 2):
        stem = f"global_monthly_2018_{month:02d}_mosaic_TEST"
        profile = {"driver": "GTiff", "width": 20, "height": 20,
                   "count": 1, "dtype": "uint8", "crs": "EPSG:32632",
                   "transform": from_origin(500000, 5000020, 1, 1)}
        for path in (tmp_path / "images" / f"{stem}.tif",
                     tmp_path / "UDM_masks" / f"{stem}_UDM.tif"):
            with rasterio.open(path, "w", **profile) as raster:
                raster.write(np.zeros((1, 20, 20), dtype=np.uint8))
        shapes = [box(500001, 5000001, 500005, 5000005)]
        if month == 2:
            shapes.append(box(500010, 5000010, 500015, 5000015))
        gpd.GeoDataFrame({"Id": [0] * len(shapes)}, geometry=shapes,
                         crs=32632).to_crs(4326).to_file(
            tmp_path / "labels" / f"{stem}_Buildings.geojson",
            driver="GeoJSON", index=False,
        )
    months = temporal.load_validated_temporal_series(tmp_path)
    try:
        changes = matching.analyze_building_changes(*months,
                                                   target_crs=32632)
        changes = attach_original_geometries(changes, *months)
        grid = create_grid((500000, 5000000, 500020, 5000020), 32632, 10)
        aggregated = aggregate_changes(changes, grid)
        monthly = calculate_monthly_statistics([aggregated])
        assert monthly["building_count"].tolist() == [1, 2]
        assert monthly.loc[1, "new_count"] == 1
        assert monthly.loc[1, "area_change_m2"] == pytest.approx(25, abs=1e-5)
    finally:
        for month in months:
            month.close()
