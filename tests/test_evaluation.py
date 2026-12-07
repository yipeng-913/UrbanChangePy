"""Unit tests for matching metrics and reference ID validation."""

import geopandas as gpd
import pytest
from shapely.geometry import box

from urbanchangepy.matching import evaluate_matching


def _reference(ids: list[int]) -> gpd.GeoDataFrame:
    """Construct reference footprints with the SpaceNet Id property."""
    return gpd.GeoDataFrame(
        {"Id": ids}, geometry=[box(i, 0, i + 1, 1) for i in range(len(ids))],
        crs="EPSG:32632",
    )


def test_evaluation_metrics() -> None:
    """Count one correct association, one incorrect and one missed."""
    a = _reference([1, 2, 3])
    b = _reference([1, 2, 4])
    metrics = evaluate_matching([(0, 0, 1.0), (1, 2, 0.6)], a, b)
    assert metrics == {
        "tp": 1, "fp": 1, "fn": 1,
        "precision": 0.5, "recall": 0.5, "f1": 0.5,
    }


def test_reference_ids_and_undefined_metrics() -> None:
    """Reuse ID checks and report undefined ratios without division errors."""
    with pytest.raises(ValueError):
        evaluate_matching([], _reference([1, 1]), _reference([1]))
    metrics = evaluate_matching([], _reference([1]), _reference([2]))
    assert metrics["precision"] is None
    assert metrics["recall"] is None
    assert metrics["f1"] is None
