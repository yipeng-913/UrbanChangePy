from pathlib import Path

import geopandas as gpd

from urbanchangepy.matching.building_matching import match_buildings


SAMPLE_AOI = "L15-0506E-1204N_2027_3374_13"
IOU_THRESHOLD = 0.5


def load_reference_footprints(path: Path) -> gpd.GeoDataFrame:
    """Load reference footprints with a unique, non-null ID for each row."""
    if not path.is_file():
        raise FileNotFoundError(f"Reference footprint file not found: {path}")

    footprints = gpd.read_file(path)

    if "Id" not in footprints.columns:
        raise ValueError(f"Reference footprint file has no Id column: {path}")

    ids = footprints["Id"]
    if ids.isna().any() or not ids.is_unique:
        raise ValueError(f"Reference IDs must be unique and non-null: {path}")

    return footprints


def main() -> None:
    """Evaluate the January and February 2018 matches and print the results."""
    repo_root = Path(__file__).resolve().parent
    folder = repo_root / "data" / "sample" / SAMPLE_AOI / "labels_match"

    january = load_reference_footprints(
        folder / f"global_monthly_2018_01_mosaic_{SAMPLE_AOI}_Buildings.geojson"
    )
    february = load_reference_footprints(
        folder / f"global_monthly_2018_02_mosaic_{SAMPLE_AOI}_Buildings.geojson"
    )

    projected_crs = january.estimate_utm_crs()
    # Pass only geometry to the matcher and use IDs afterwards for scoring.
    matches = match_buildings(
        january[["geometry"]].to_crs(projected_crs),
        february[["geometry"]].to_crs(projected_crs),
        iou_threshold=IOU_THRESHOLD,
    )

    correct = sum(
        january["Id"].iloc[row_t1] == february["Id"].iloc[row_t2]
        for row_t1, row_t2, _ in matches
    )
    reference_count = len(set(january["Id"]) & set(february["Id"]))

    print("Predicted pairs:", len(matches))
    print("Reference pairs:", reference_count)
    print("Correct pairs:", correct)
    print("Precision:", f"{correct / len(matches):.2%}" if matches else "N/A")
    print("Recall:", f"{correct / reference_count:.2%}" if reference_count else "N/A")


if __name__ == "__main__":
    main()