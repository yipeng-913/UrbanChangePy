"""Generate a tiny synthetic three-month AOI, not real satellite observations."""

import argparse
from pathlib import Path

import geopandas as gpd
import numpy as np
import rasterio
from rasterio.transform import from_origin
from shapely.geometry import box


def create_demo_data(root: Path) -> None:
    """Write imagery, UDM, raw labels and reference IDs for three months."""
    crs = "EPSG:32632"
    x, y = 500000, 5000000
    for folder in ("images", "labels", "UDM_masks", "labels_match"):
        (root / folder).mkdir(parents=True, exist_ok=True)
    stable = box(x + 10, y + 10, x + 25, y + 25)
    original = box(x + 50, y + 20, x + 70, y + 40)
    expanded = box(x + 50, y + 20, x + 75, y + 40)
    removed = box(x + 110, y + 20, x + 125, y + 35)
    new = box(x + 130, y + 120, x + 150, y + 140)
    extra = box(x + 20, y + 130, x + 35, y + 145)
    samples = [
        [(1, stable), (2, original), (3, removed)],
        [(1, stable), (2, expanded), (4, new)],
        [(1, stable), (2, expanded), (4, new), (5, extra)],
    ]
    profile = dict(driver="GTiff", width=200, height=200, count=1,
                   dtype="uint8", crs=crs,
                   transform=from_origin(x, y + 200, 1, 1))
    for i, records in enumerate(samples, start=1):
        stem = f"global_monthly_2018_{i:02d}_mosaic_DEMO"
        with rasterio.open(root / "images" / f"{stem}.tif", "w",
                           **profile) as dst:
            dst.write(np.full((200, 200), 100, dtype=np.uint8), 1)
        with rasterio.open(root / "UDM_masks" / f"{stem}_UDM.tif", "w",
                           **profile) as dst:
            dst.write(np.zeros((200, 200), dtype=np.uint8), 1)
        labels = gpd.GeoDataFrame(
            {"Id": [item[0] for item in records]},
            geometry=[item[1] for item in records], crs=crs,
        ).to_crs(4326)
        labels.to_file(root / "labels_match" / f"{stem}_Buildings.geojson",
                       driver="GeoJSON", index=False)
        labels["Id"] = 0
        labels.to_file(root / "labels" / f"{stem}_Buildings.geojson",
                       driver="GeoJSON", index=False)


def main() -> None:
    """Create the synthetic AOI in the requested directory."""
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path, default=Path("data/demo"))
    args = parser.parse_args()
    create_demo_data(args.output)
    print(f"Synthetic demo dataset created: {args.output}")


if __name__ == "__main__":
    main()
