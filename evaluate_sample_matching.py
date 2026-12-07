"""Evaluate geometry-only matching on two SpaceNet 7 reference label files."""

import argparse
from pathlib import Path

# PERSON 1 REUSE: load GeoJSON and perform coordinate transformations.
from urbanchangepy.preprocessing.vector import load_building_footprints
from urbanchangepy.preprocessing.validation import reproject_vector
from urbanchangepy.matching import evaluate_matching, match_buildings

SAMPLE_AOI = "L15-0506E-1204N_2027_3374_13"
DEFAULT_REFERENCE = Path("data/sample") / SAMPLE_AOI / "labels_match"


def main() -> None:
    """Read reference files, match by geometry and print evaluation metrics."""
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--reference-dir", type=Path, default=DEFAULT_REFERENCE
    )
    parser.add_argument("--aoi", default=SAMPLE_AOI)
    parser.add_argument("--t1", default="2018-01")
    parser.add_argument("--t2", default="2018-02")
    parser.add_argument("--iou-threshold", type=float, default=0.5)
    args = parser.parse_args()

    references = []
    for period in (args.t1, args.t2):
        filename = (
            f"global_monthly_{period.replace('-', '_')}_mosaic_"
            f"{args.aoi}_Buildings.geojson"
        )
        # PERSON 1 REUSE: file existence and GeoJSON format checks.
        references.append(
            load_building_footprints(args.reference_dir / filename)
        )
    reference_t1, reference_t2 = references
    target_crs = reference_t1.estimate_utm_crs()
    # PERSON 1 REUSE: use copies in a common metric CRS; hide reference IDs.
    t1 = reproject_vector(reference_t1[["geometry"]], target_crs)
    t2 = reproject_vector(reference_t2[["geometry"]], target_crs)
    matches = match_buildings(t1, t2, args.iou_threshold)
    metrics = evaluate_matching(matches, reference_t1, reference_t2)
    for name, value in metrics.items():
        print(f"{name}: {value}")


if __name__ == "__main__":
    main()
