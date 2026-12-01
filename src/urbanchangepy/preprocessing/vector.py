"""Vector data loading and validation for building footprints."""

from pathlib import Path

import geopandas as gpd
from geopandas import GeoDataFrame


def load_building_footprints(file_path: str | Path) -> GeoDataFrame:
    """Load building footprints from a GeoJSON file.

    Args:
        file_path: Path to a ``.geojson`` or ``.json`` file.

    Returns:
        The loaded building footprints as a GeoDataFrame.

    Raises:
        FileNotFoundError: If the file does not exist.
        ValueError: If the path has an unsupported file extension.

    Errors raised by ``geopandas.read_file`` propagate when file contents are
    unreadable or malformed.
    """
    path = Path(file_path)
    if not path.is_file():
        raise FileNotFoundError(f"File not found: {path}")

    if path.suffix.lower() not in {".geojson", ".json"}:
        raise ValueError(f"Unsupported vector file format: {path.suffix}")

    return gpd.read_file(path)


def validate_geometries(footprints: GeoDataFrame) -> None:
    """Raise if footprints contain missing, empty, or invalid geometries.

    Args:
        footprints: Building footprints to validate.

    Raises:
        TypeError: If ``footprints`` is not a GeoDataFrame.
        ValueError: If the active geometry column is absent or contains invalid
            geometry values. The error lists the affected row indices.
    """
    _require_geodataframe(footprints)

    try:
        geometries = footprints.geometry
    except AttributeError:
        raise ValueError("GeoDataFrame has no active geometry column")

    missing_mask = geometries.isna()
    missing_rows = footprints.index[missing_mask].tolist()
    empty_rows = footprints.index[~missing_mask & geometries.is_empty].tolist()
    invalid_rows = footprints.index[
        ~missing_mask & ~geometries.is_valid
    ].tolist()

    problems = []
    if missing_rows:
        problems.append(f"missing geometries at rows {missing_rows}")
    if empty_rows:
        problems.append(f"empty geometries at rows {empty_rows}")
    if invalid_rows:
        problems.append(f"invalid geometries at rows {invalid_rows}")

    if problems:
        raise ValueError("; ".join(problems))


def check_building_ids(
    footprints: GeoDataFrame,
    id_column: str = "building_id",
) -> None:
    """Raise an error if building IDs are missing or duplicated.

    Blank strings are treated as missing IDs. Duplicate detection is
    case-sensitive and reports every row containing a repeated ID.

    Args:
        footprints: Building footprints whose IDs should be checked.
        id_column: Name of the column containing building IDs.

    Raises:
        TypeError: If ``footprints`` is not a GeoDataFrame.
        ValueError: If the ID column is absent or contains missing or duplicate
            IDs. The error lists the affected row indices.
    """
    _require_geodataframe(footprints)

    if id_column not in footprints.columns:
        raise ValueError(f"Missing building ID column: {id_column}")

    ids = footprints[id_column]
    missing_mask = ids.isna() | ids.map(
        lambda value: isinstance(value, str) and not value.strip()
    )
    duplicate_mask = ids.duplicated(keep=False) & ~missing_mask

    problems = []
    if missing_mask.any():
        missing_rows = footprints.index[missing_mask].tolist()
        problems.append(
            f"missing building IDs at rows {missing_rows}"
        )
    if duplicate_mask.any():
        problems.append(
            "duplicate building IDs at rows "
            f"{footprints.index[duplicate_mask].tolist()}"
        )

    if problems:
        raise ValueError("; ".join(problems))


def _require_geodataframe(footprints: GeoDataFrame) -> None:
    """Check that a validator received a GeoDataFrame."""
    if not isinstance(footprints, GeoDataFrame):
        raise TypeError("footprints must be a GeoDataFrame")
