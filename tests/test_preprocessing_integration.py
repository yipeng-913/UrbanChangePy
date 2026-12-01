"""Integration checks against a local SpaceNet 7 sample AOI."""

import os
from pathlib import Path

import pytest

from urbanchangepy.preprocessing.temporal import load_validated_temporal_series


def test_spacenet7_sample_preprocessing_workflow():
    """Load and validate a real monthly SpaceNet 7 AOI when available."""
    configured_sample = os.environ.get("URBANCHANGEPY_SPACENET_SAMPLE")
    if configured_sample:
        sample_directory = Path(configured_sample)
        if not sample_directory.is_dir():
            pytest.fail(
                "URBANCHANGEPY_SPACENET_SAMPLE does not name a directory: "
                f"{sample_directory}"
            )
    else:
        sample_directory = (
            Path(__file__).resolve().parents[1]
            / "data"
            / "sample"
            / "L15-0506E-1204N_2027_3374_13"
        )
        if not sample_directory.is_dir():
            pytest.skip("SpaceNet 7 sample AOI is not available")

    temporal_data = load_validated_temporal_series(sample_directory)
    try:
        assert len(temporal_data) == 24
        assert temporal_data[0].period == "2018-01"
        assert temporal_data[-1].period == "2019-12"
        assert sum(len(item.footprints) for item in temporal_data) > 0
        assert any(item.udm is not None for item in temporal_data)
    finally:
        for item in temporal_data:
            item.close()
