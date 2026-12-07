"""Test urban growth formulas and undefined growth."""

import math

import pytest

from urbanchangepy.analysis.statistics import (
    calculate_building_density,
    calculate_coverage_ratio,
    calculate_growth_rate,
)


def test_indicators() -> None:
    """Check percentage and square-kilometre units."""
    assert calculate_growth_rate(100, 120) == 20
    assert calculate_building_density(50, 1_000_000) == 50
    assert calculate_coverage_ratio(2500, 10000) == 25
    assert math.isnan(calculate_growth_rate(0, 3))


def test_invalid_indicators() -> None:
    """Reject negative counts, zero area and impossible coverage."""
    with pytest.raises(ValueError):
        calculate_growth_rate(-1, 1)
    with pytest.raises(ValueError):
        calculate_building_density(5, 0)
    with pytest.raises(ValueError):
        calculate_coverage_ratio(200, 100)
