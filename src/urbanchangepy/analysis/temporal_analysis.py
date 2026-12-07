"""Summarize consecutive fixed-grid comparisons by observation month."""

from collections.abc import Sequence

import geopandas as gpd
import pandas as pd

from .statistics import (
    calculate_building_density,
    calculate_coverage_ratio,
    calculate_growth_rate,
)


def calculate_monthly_statistics(
    comparisons: Sequence[gpd.GeoDataFrame],
    *,
    require_consecutive: bool = True,
) -> pd.DataFrame:
    """Return baseline and comparison summaries in observation order.

    Args:
        comparisons: Aggregated grids in time order, with the same cells
            and period_t1/period_t2 columns.
        require_consecutive: Keep strict monthly validation by default.
            False permits one direct endpoint comparison only.

    Returns:
        Monthly observed stock and quality-supported change indicators.
        The first month has no preceding event counts or growth rate.
    """
    if not comparisons:
        raise ValueError("At least one comparison is required")
    if not require_consecutive and len(comparisons) != 1:
        raise ValueError("Endpoint mode requires exactly one comparison")
    rows = []
    first = comparisons[0]
    reference = first.sort_values("grid_id").reset_index(drop=True)
    area = float(first["cell_area_m2"].sum())
    previous_period = None
    previous_count = None
    for grid in comparisons:
        current = grid.sort_values("grid_id").reset_index(drop=True)
        if (current.crs != reference.crs
                or not current["grid_id"].equals(reference["grid_id"])
                or not current.geometry.equals(reference.geometry)):
            raise ValueError("All comparisons must use the same fixed grid")
        periods = []
        for col in ("period_t1", "period_t2"):
            values = grid[col].unique()
            if len(values) != 1:
                raise ValueError("One period per comparison is required")
            periods.append(pd.Period(values[0], freq="M"))
        t1, t2 = periods
        if t2 <= t1:
            raise ValueError("T1 must precede T2")
        if (require_consecutive and t2 != t1 + 1) or (
            previous_period is not None and t1 != previous_period
        ):
            raise ValueError("Comparisons must be consecutive and ordered")
        count_t1 = int(grid["building_count_t1"].sum())
        count_t2 = int(grid["building_count_t2"].sum())
        cov_t1 = float(grid["coverage_area_t1_m2"].sum())
        cov_t2 = float(grid["coverage_area_t2_m2"].sum())
        if previous_count is not None and previous_count != count_t1:
            raise ValueError("Adjacent comparisons disagree on stock count")
        if not rows:
            rows.append({"period": str(t1), "building_count": count_t1,
                         "coverage_area_m2": cov_t1})
        row = {"period": str(t2), "building_count": count_t2,
               "coverage_area_m2": cov_t2,
               "growth_rate_pct": calculate_growth_rate(count_t1, count_t2)}
        if not require_consecutive:
            row["interval_months"] = t2.ordinal - t1.ordinal
        for col in ("new_count", "removed_count", "modified_count",
                    "unchanged_count", "uncertain_count", "net_change",
                    "observed_net_change", "area_change_m2",
                    "observed_area_change_m2"):
            row[col] = grid[col].sum()
        rows.append(row)
        previous_period = t2
        previous_count = count_t2
    result = pd.DataFrame(rows)
    result["study_area_m2"] = area
    result["density_km2"] = [
        calculate_building_density(n, area) for n in result["building_count"]
    ]
    result["coverage_ratio_pct"] = [
        calculate_coverage_ratio(c, area) for c in result["coverage_area_m2"]
    ]
    return result
