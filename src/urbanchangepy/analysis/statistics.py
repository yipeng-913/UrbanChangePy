"""Calculate interpretable urban growth indicators."""

import math

import numpy as np
import pandas as pd


def calculate_growth_rate(count_t1: int, count_t2: int) -> float:
    """Return percentage count growth, or NaN for a zero baseline."""
    if not all(math.isfinite(n) and n >= 0 for n in (count_t1, count_t2)):
        raise ValueError("Counts must be finite and nonnegative")
    return (count_t2 - count_t1) / count_t1 * 100 if count_t1 else np.nan


def calculate_building_density(count: int, area_m2: float) -> float:
    """Return the number of buildings per square kilometre."""
    if not math.isfinite(count) or count < 0:
        raise ValueError("Count must be finite and nonnegative")
    if not math.isfinite(area_m2) or area_m2 <= 0:
        raise ValueError("Area must be positive and finite")
    return count * 1_000_000 / area_m2


def calculate_coverage_ratio(coverage_m2: float, area_m2: float) -> float:
    """Return union footprint coverage as a percentage of study area."""
    if not math.isfinite(area_m2) or area_m2 <= 0:
        raise ValueError("Area must be positive and finite")
    if not math.isfinite(coverage_m2) or not 0 <= coverage_m2 <= (
        area_m2 + max(1e-8, area_m2 * 1e-9)
    ):
        raise ValueError("Coverage must be within the study area")
    return min(100.0, coverage_m2 / area_m2 * 100)


def add_indicators(data: pd.DataFrame) -> pd.DataFrame:
    """Add observed stock metrics and quality-supported event balance.

    The observed stock includes uncertain annotations. Event counts exclude
    uncertain changes; net_change is new_count minus removed_count.
    """
    result = data.copy()
    result["net_change"] = result["new_count"] - result["removed_count"]
    result["observed_net_change"] = (
        result["building_count_t2"] - result["building_count_t1"]
    )
    result["growth_rate_pct"] = [
        calculate_growth_rate(a, b) for a, b in zip(
            result["building_count_t1"], result["building_count_t2"]
        )
    ]
    for suffix in ("t1", "t2"):
        result[f"density_{suffix}_km2"] = [
            calculate_building_density(n, a) for n, a in zip(
                result[f"building_count_{suffix}"], result["cell_area_m2"]
            )
        ]
        result[f"coverage_ratio_{suffix}_pct"] = [
            calculate_coverage_ratio(c, a) for c, a in zip(
                result[f"coverage_area_{suffix}_m2"], result["cell_area_m2"]
            )
        ]
    result["observed_area_change_m2"] = (
        result["coverage_area_t2_m2"] - result["coverage_area_t1_m2"]
    )
    return result
