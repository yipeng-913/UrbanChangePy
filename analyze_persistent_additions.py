"""Screen monthly label gaps and export persistent new building candidates."""

import argparse
from pathlib import Path

import geopandas as gpd
import pandas as pd

from urbanchangepy.matching.reference_history import load_reference_history


def screen_label_gaps(
    ids_by_month: dict[pd.Period, set], threshold: float
) -> pd.DataFrame:
    """Measure missing middle-month IDs against IDs shared by both neighbors."""
    records = []
    for period, current_ids in sorted(ids_by_month.items()):
        previous_ids = ids_by_month.get(period - 1)
        next_ids = ids_by_month.get(period + 1)
        shared_count = missing_count = fraction = None
        status = "not_assessable"
        if previous_ids is not None and next_ids is not None:
            shared_ids = previous_ids & next_ids
            shared_count = len(shared_ids)
            missing_count = len(shared_ids - current_ids)
            if shared_count:
                fraction = missing_count / shared_count
                status = "suspect" if fraction >= threshold else "below_threshold"
        restored_count = missing_count or 0
        records.append((period, len(current_ids), shared_count, missing_count,
                        fraction, threshold, status, restored_count,
                        len(current_ids) + restored_count))
    result = pd.DataFrame(records, columns=[
        "period", "building_count", "shared_neighbor_id_count",
        "missing_middle_id_count", "label_gap_fraction", "label_gap_threshold",
        "label_gap_status", "restored_building_count", "corrected_building_count",
    ])
    for column in ("shared_neighbor_id_count", "missing_middle_id_count"):
        result[column] = result[column].astype("Int64")
    corrected_counts = result.set_index("period")["corrected_building_count"]
    previous_counts = (result["period"] - 1).map(corrected_counts)
    result["corrected_growth_rate_pct"] = (
        result["corrected_building_count"].sub(previous_counts)
        .div(previous_counts.where(previous_counts.gt(0))).mul(100)
    )
    result["period"] = result["period"].astype(str)
    return result


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--aoi", required=True, type=Path)
    parser.add_argument("--output", type=Path,
                        default=Path("outputs/persistent_new_candidates.geojson"))
    parser.add_argument("--label-gap-threshold", type=float, default=0.10,
                        help="Flag gap fractions at or above this value (default: 0.10)")
    args = parser.parse_args()
    if not 0 < args.label_gap_threshold <= 1:
        parser.error("--label-gap-threshold must be in (0, 1]")

    layers = load_reference_history(args.aoi)

    periods = sorted(layers)
    eligible = {
        period for period in periods
        if all(period + offset in layers for offset in (-1, 1, 2))
    }
    if not periods:
        parser.error("No monthly building files found in labels_match")

    ids_by_month = {period: set(layer.index) for period, layer in layers.items()}
    seen = set()
    records = []
    for period in periods:
        ids = ids_by_month[period]
        if period in eligible:
            candidates = (ids - seen) & ids_by_month[period + 1] & ids_by_month[period + 2]
            layer = layers[period]
            if candidates:
                for building_id, geometry in layer.geometry.items():
                    if building_id in candidates:
                        records.append((building_id, str(period), str(period + 2), geometry))
        seen.update(ids)

    result = gpd.GeoDataFrame(
        records, columns=["building_id", "first_seen", "persistent_through", "geometry"],
        geometry="geometry", crs=4326,
    )
    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.output.write_text(result.to_json(drop_id=True), encoding="utf-8")
    quality = screen_label_gaps(ids_by_month, args.label_gap_threshold)
    quality_path = args.output.with_name("monthly_label_quality.csv")
    quality.to_csv(quality_path, index=False)
    suspect_count = quality["label_gap_status"].eq("suspect").sum()
    print(f"Flagged {suspect_count} suspect months in {quality_path}")
    if not eligible:
        print("Persistent additions need four consecutive months of reference labels.")
    print(f"Exported {len(result)} persistent new candidates to {args.output}")


if __name__ == "__main__":
    main()
