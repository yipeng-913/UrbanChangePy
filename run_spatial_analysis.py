"""Run the three-person SpaceNet 7 workflow from the repository root."""

import argparse
import re
from collections.abc import Sequence
from pathlib import Path
from typing import TYPE_CHECKING

import geopandas as gpd
import matplotlib
import pandas as pd
from shapely.geometry import Polygon

matplotlib.use("Agg")

from urbanchangepy.analysis import (  # noqa: E402
    aggregate_changes,
    attach_original_geometries,
    calculate_monthly_statistics,
    create_grid,
)
from urbanchangepy.analysis.export import export_results  # noqa: E402

if TYPE_CHECKING:
    from urbanchangepy.preprocessing.temporal import TemporalData

DEFAULT_AOI = Path("data/sample/L15-0506E-1204N_2027_3374_13")


def select_month_pairs(
    months: Sequence["TemporalData"],
    t1: str | None = None,
    t2: str | None = None,
    mode: str = "series",
) -> list[tuple["TemporalData", "TemporalData"]]:
    """Select endpoint or consecutive pairs from validated monthly data.

    Args:
        months: Ordered monthly items returned by Person 1.
        t1: Optional first month in YYYY-MM format.
        t2: Optional last month in YYYY-MM format.
        mode: 'series' for adjacent pairs or 'pair' for endpoints.

    Returns:
        A list of ordered TemporalData pairs for Person 2.
    """
    if mode not in ("series", "pair"):
        raise ValueError("Mode must be 'series' or 'pair'")
    if len(months) < 2:
        raise ValueError("At least two monthly observations are needed")
    if (t1 is None) != (t2 is None) or (mode == "pair" and t1 is None):
        raise ValueError("Provide both --t1 and --t2 for a selected period")
    if t1 is None:
        return list(zip(months[:-1], months[1:]))
    for value in (t1, t2):
        if not re.fullmatch(r"[0-9]{4}-(0[1-9]|1[0-2])", value):
            raise ValueError("Dates must use YYYY-MM format")
    if t1 >= t2:
        raise ValueError("T1 must precede T2")
    by_period = {month.period: month for month in months}
    if t1 not in by_period or t2 not in by_period:
        raise ValueError(
            f"Requested months not found. Available range: "
            f"{months[0].period} to {months[-1].period}"
        )
    if mode == "pair":
        return [(by_period[t1], by_period[t2])]
    selected = [month for month in months if t1 <= month.period <= t2]
    return list(zip(selected[:-1], selected[1:]))


def main() -> None:
    """Load one AOI, analyze selected months and export all results."""
    # PERSON 1 REUSE: load monthly data and retain caller-owned resources.
    from urbanchangepy.preprocessing.temporal import (
        load_validated_temporal_series,
    )
    from urbanchangepy.preprocessing.validation import reproject_vector
    # PERSON 2 REUSE: use the public four-module matching interface.
    from urbanchangepy.matching import analyze_building_changes
    from urbanchangepy.matching.reference_history import (
        analyze_reference_changes,
        load_reference_history,
    )

    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--aoi", type=Path, default=DEFAULT_AOI)
    parser.add_argument("--cell-size", type=float, default=100)
    parser.add_argument("--iou-threshold", type=float, default=0.5)
    parser.add_argument("--output", type=Path, default=Path("outputs"))
    parser.add_argument("--t1", help="Start month (YYYY-MM)")
    parser.add_argument("--t2", help="End month (YYYY-MM)")
    parser.add_argument("--mode", choices=("series", "pair"),
                        default="series")
    parser.add_argument("--min-usable-fraction", type=float, default=0.8)
    args = parser.parse_args()

    months = load_validated_temporal_series(args.aoi)
    try:
        try:
            pairs = select_month_pairs(months, args.t1, args.t2, args.mode)
        except ValueError as exc:
            parser.error(str(exc))
        # PERSON 1 INTERFACE: use the common raster extent, not the extent
        # of changing buildings. The loader checks monthly grid alignment.
        image = pairs[0][0].image
        corners = [image.transform * p for p in (
            (0, 0), (image.width, 0), (image.width, image.height),
            (0, image.height),
        )]
        aoi = gpd.GeoDataFrame(geometry=[Polygon(corners)], crs=image.crs)
        target_crs = aoi.estimate_utm_crs()
        study_area = reproject_vector(aoi, target_crs).geometry.iloc[0]
        grid = create_grid(study_area.bounds, target_crs, args.cell_size,
                           study_area=study_area)
        change_frames = []
        grid_frames = []
        history = load_reference_history(args.aoi)
        reference_ids = all(
            pd.Period(month.period, freq="M") in history
            for pair in pairs for month in pair
        )
        method = "reference_ids" if reference_ids else "geometry_udm"
        for t1, t2 in pairs:
            if reference_ids:
                changes = analyze_reference_changes(
                    history, t1.period, t2.period, target_crs, study_area=study_area
                )
            else:
                changes = analyze_building_changes(
                    t1, t2, target_crs=target_crs,
                    iou_threshold=args.iou_threshold,
                    min_usable_fraction=args.min_usable_fraction,
                )
                changes = attach_original_geometries(changes, t1, t2)
            changes["analysis_method"] = method
            aggregated = aggregate_changes(changes, grid)
            aggregated["analysis_method"] = method
            aggregated["period_t1"] = t1.period
            aggregated["period_t2"] = t2.period
            change_frames.append(changes)
            grid_frames.append(aggregated)
            print(f"Analyzed {t1.period} -> {t2.period}: {len(changes)} rows")
        monthly = calculate_monthly_statistics(
            grid_frames, require_consecutive=(args.mode == "series")
        )
        monthly["analysis_method"] = method
        all_changes = gpd.GeoDataFrame(pd.concat(change_frames,
                                       ignore_index=True), crs=target_crs)
        all_grids = gpd.GeoDataFrame(pd.concat(grid_frames,
                                     ignore_index=True), crs=target_crs)
        export_results(all_changes, all_grids, monthly, args.output, mode=args.mode)
        print(monthly.to_string(index=False))
    finally:
        # PERSON 1 REUSE: resources belong to the temporal loader's caller.
        for month in months:
            month.close()


if __name__ == "__main__":
    main()
