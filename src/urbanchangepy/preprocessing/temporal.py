"""Loading and validation helpers for monthly geospatial datasets."""

from __future__ import annotations

import re
from dataclasses import dataclass
from datetime import date, datetime
from pathlib import Path
from types import TracebackType
from typing import Sequence

from geopandas import GeoDataFrame
from rasterio.io import DatasetReader

from urbanchangepy.preprocessing.raster import (
    check_udm_alignment,
    load_satellite_image,
    load_udm_mask,
)
from urbanchangepy.preprocessing.validation import (
    check_spatial_overlap,
    validate_crs,
    validate_raster_metadata,
    validate_vector_data,
)
from urbanchangepy.preprocessing.vector import (
    load_building_footprints,
    validate_geometries,
)


@dataclass
class TemporalData:
    """Loaded raster, footprint, and optional UDM resources for one month."""

    period: str
    image_path: Path
    image: DatasetReader
    footprints_path: Path
    footprints: GeoDataFrame
    udm_path: Path | None
    udm: DatasetReader | None

    def close(self) -> None:
        """Close open raster file handles owned by this temporal item."""
        self.image.close()
        if self.udm is not None:
            self.udm.close()

    def __enter__(self) -> TemporalData:
        return self

    def __exit__(
        self,
        exc_type: type[BaseException] | None,
        exc_value: BaseException | None,
        traceback: TracebackType | None,
    ) -> None:
        self.close()


def load_temporal_data(
    data_directory: str | Path,
    period: str | date | datetime,
) -> TemporalData:
    """Load imagery, building annotations, and any UDM for a month.

    The directory is expected to contain ``images``, ``labels``, and
    ``UDM_masks`` subdirectories. Period strings may use ``YYYY-MM``,
    ``YYYY_MM``, or a full ISO date; full dates select their containing month.
    The UDM is optional because the SpaceNet 7 sample does not provide one for
    every month.

    Args:
        data_directory: Root directory for one AOI's monthly data.
        period: Month or date to load.

    Returns:
        A context-manageable ``TemporalData`` object. Its raster readers are
        closed when the object is closed or used in a ``with`` statement.

    Raises:
        FileNotFoundError: If the directory, image, or building annotations
            cannot be found.
        ValueError: If the period is invalid or a period has multiple matching
            files.
    """
    root = Path(data_directory)
    if not root.is_dir():
        raise FileNotFoundError(f"Temporal data directory not found: {root}")
    month = _normalize_month(period)

    image_path = _find_one(
        root / "images",
        f"*monthly_{month.replace('-', '_')}_mosaic_*.tif",
        required=True,
        description=f"satellite image for {month}",
    )
    footprints_path = _find_one(
        root / "labels",
        f"*monthly_{month.replace('-', '_')}_mosaic_*Buildings.geojson",
        required=True,
        description=f"building annotations for {month}",
    )
    udm_path = _find_one(
        root / "UDM_masks",
        f"*monthly_{month.replace('-', '_')}_mosaic_*_UDM.tif",
        required=False,
        description=f"UDM mask for {month}",
    )

    image = None
    udm = None
    try:
        image = load_satellite_image(image_path)
        footprints = load_building_footprints(footprints_path)
        if udm_path is not None:
            udm = load_udm_mask(udm_path)
        return TemporalData(
            period=month,
            image_path=image_path,
            image=image,
            footprints_path=footprints_path,
            footprints=footprints,
            udm_path=udm_path,
            udm=udm,
        )
    except Exception:
        if image is not None:
            image.close()
        if udm is not None:
            udm.close()
        raise


def load_validated_temporal_series(
    data_directory: str | Path,
    *,
    id_column: str | None = None,
    require_udm: bool = False,
    require_building_ids: bool = False,
    require_contiguous: bool = True,
) -> list[TemporalData]:
    """Load and validate every monthly image found in one AOI directory.

    Months are discovered from filenames under ``images``. Each discovered
    month must have building annotations. UDM files remain optional unless
    ``require_udm`` is set. If loading or validation fails, opened raster
    readers are closed before the exception is raised.

    Args:
        data_directory: Root directory for one AOI's monthly data.
        id_column: Building ID column to require in every label layer.
        require_udm: Require a UDM for every discovered month.
        require_building_ids: Require a canonical building ID field.
        require_contiguous: Require every month between the first and last.

    Returns:
        Loaded temporal items. Call ``close()`` on each item when finished, or
        use each item as a context manager.

    Raises:
        FileNotFoundError: If the directory contains no monthly images or a
            discovered month is missing required data.
        ValueError: If temporal data is ambiguous or fails validation.
    """
    root = Path(data_directory)
    image_directory = root / "images"
    if not image_directory.is_dir():
        raise FileNotFoundError(
            f"Satellite image directory not found: {image_directory}"
        )

    image_paths = sorted(
        [*image_directory.glob("*.tif"), *image_directory.glob("*.tiff")]
    )
    months = []
    for path in image_paths:
        match = re.search(r"monthly_(\d{4})_(\d{2})_mosaic_", path.name)
        if match:
            months.append(f"{match.group(1)}-{match.group(2)}")
    if not months:
        raise FileNotFoundError(
            f"No monthly satellite images found in {image_directory}"
        )
    months.sort()

    items: list[TemporalData] = []
    try:
        for month in months:
            items.append(load_temporal_data(root, month))
        validate_temporal_data(
            items,
            id_column=id_column,
            require_udm=require_udm,
            require_building_ids=require_building_ids,
            require_contiguous=require_contiguous,
        )
        return items
    except Exception:
        for item in items:
            item.close()
        raise


def check_spatial_alignment(data: Sequence[TemporalData]) -> None:
    """Check that monthly imagery grids match and annotations cover imagery.

    Vector features may use a different CRS from imagery; their extents are
    transformed for the overlap check. Any UDM must match its image's CRS,
    dimensions, and pixel grid exactly.

    Args:
        data: Temporal items to compare.

    Raises:
        ValueError: If the sequence is empty, image grids differ, any layer
            lacks a CRS, annotations do not overlap imagery, or a UDM is
            misaligned.
    """
    if not data:
        raise ValueError("At least one temporal item is required")

    reference = data[0]
    reference_crs = validate_crs(reference.image)
    validate_raster_metadata(reference.image)

    for item in data:
        validate_raster_metadata(item.image, expected_crs=reference_crs)
        if (item.image.width, item.image.height) != (
            reference.image.width,
            reference.image.height,
        ):
            raise ValueError(f"Image dimensions differ for {item.period}")
        if not item.image.transform.almost_equals(reference.image.transform):
            raise ValueError(f"Image pixel grid differs for {item.period}")
        if not check_spatial_overlap(item.image, item.footprints):
            raise ValueError(
                "Building annotations do not overlap imagery for "
                f"{item.period}"
            )
        if item.udm is not None:
            check_udm_alignment(item.udm, item.image)


def validate_temporal_data(
    data: Sequence[TemporalData],
    *,
    id_column: str | None = None,
    require_udm: bool = False,
    require_building_ids: bool = False,
    require_contiguous: bool = True,
) -> None:
    """Validate monthly completeness, metadata, IDs, and spatial consistency.

    By default every supplied month must have imagery and building labels,
    months between the first and last item must be contiguous, and UDM coverage
    may be partial. Set ``require_udm`` when every month must have a mask.
    The common ``building_id`` property is validated automatically. An
    ``Id`` field is not assumed to be a building ID because the raw SpaceNet 7
    sample contains a repeated placeholder value in that field. Supply
    ``id_column="Id"`` to validate it explicitly.

    Args:
        data: Temporal items to validate.
        id_column: Building ID column to require in every label layer.
        require_udm: Require a UDM for each month if ``True``.
        require_building_ids: Require an identifiable ID column in every label
            layer if ``True``.
        require_contiguous: Require every intervening calendar month if
            ``True``.

    Raises:
        ValueError: If there are duplicate or missing months, a required UDM is
            absent, or any raster/vector data fails validation.
    """
    if not data:
        raise ValueError("At least one temporal item is required")

    months = [_normalize_month(item.period) for item in data]
    if len(months) != len(set(months)):
        raise ValueError("Temporal data contains duplicate months")
    if require_contiguous:
        missing_months = _missing_months(months)
        if missing_months:
            raise ValueError(
                f"Temporal data is missing months: {missing_months}"
            )

    resolved_id_columns = [
        _resolve_id_column(item.footprints, id_column) for item in data
    ]
    if require_building_ids and any(
        column is None for column in resolved_id_columns
    ):
        raise ValueError(
            "Building ID column is missing from one or more months"
        )
    if len(set(resolved_id_columns)) > 1:
        raise ValueError(
            "Building ID column differs across months: "
            f"{sorted(str(column) for column in set(resolved_id_columns))}"
        )

    for item, current_id_column in zip(data, resolved_id_columns):
        if require_udm and item.udm is None:
            raise ValueError(f"UDM mask is missing for {item.period}")
        validate_raster_metadata(item.image)
        if current_id_column is None:
            validate_crs(item.footprints)
            validate_geometries(item.footprints)
        else:
            validate_vector_data(item.footprints, id_column=current_id_column)
        if item.udm is not None:
            check_udm_alignment(item.udm, item.image)

    check_spatial_alignment(data)


def _normalize_month(period: str | date | datetime) -> str:
    """Normalize a date or month string to ``YYYY-MM``."""
    if isinstance(period, (date, datetime)):
        return period.strftime("%Y-%m")
    if not isinstance(period, str):
        raise TypeError("period must be a month/date string or date object")

    normalized = period.strip().replace("_", "-")
    try:
        if len(normalized) == 7:
            return datetime.strptime(normalized, "%Y-%m").strftime("%Y-%m")
        if len(normalized) == 10:
            return date.fromisoformat(normalized).strftime("%Y-%m")
    except ValueError as error:
        raise ValueError(f"Invalid temporal period: {period}") from error
    raise ValueError(f"Invalid temporal period: {period}")


def _find_one(
    directory: Path,
    pattern: str,
    *,
    required: bool,
    description: str,
) -> Path | None:
    """Resolve one matching file, rejecting absent or ambiguous data."""
    matches = sorted(directory.glob(pattern)) if directory.is_dir() else []
    if not matches:
        if required:
            raise FileNotFoundError(f"No {description} found in {directory}")
        return None
    if len(matches) > 1:
        raise ValueError(
            f"Multiple files found for {description}: "
            f"{[path.name for path in matches]}"
        )
    return matches[0]


def _missing_months(months: Sequence[str]) -> list[str]:
    """List calendar months missing between the supplied endpoints."""
    month_dates = sorted(datetime.strptime(month, "%Y-%m") for month in months)
    current = month_dates[0]
    last = month_dates[-1]
    expected: list[str] = []
    while current <= last:
        expected.append(current.strftime("%Y-%m"))
        if current.month == 12:
            current = current.replace(year=current.year + 1, month=1)
        else:
            current = current.replace(month=current.month + 1)
    present = set(months)
    return [month for month in expected if month not in present]


def _resolve_id_column(
    footprints: GeoDataFrame,
    requested_column: str | None,
) -> str | None:
    """Choose an explicit or canonical building ID field if available."""
    if requested_column is not None:
        return requested_column
    return "building_id" if "building_id" in footprints.columns else None
