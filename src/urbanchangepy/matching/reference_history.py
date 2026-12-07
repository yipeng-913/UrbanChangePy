"""Use persistent building IDs to classify annotations over calendar months."""

import re
from pathlib import Path

import geopandas as gpd
import pandas as pd
from pyproj import CRS
from shapely.geometry.base import BaseGeometry

from .change_detection import CHANGE_COLUMNS, _change_record
from urbanchangepy.preprocessing.vector import (
    check_building_ids,
    load_building_footprints,
    validate_geometries,
)


def load_reference_history(aoi: Path) -> dict[pd.Period, gpd.GeoDataFrame]:
    """Load monthly SpaceNet reference footprints indexed by persistent ID."""
    pattern = re.compile(
        r"global_monthly_(\d{4})_(0[1-9]|1[0-2])_mosaic_"
        + re.escape(aoi.name) + r"_Buildings\.geojson"
    )
    layers = {}
    for path in sorted((aoi / "labels_match").glob("*.geojson")):
        match = pattern.fullmatch(path.name)
        if match is None:
            continue
        period = pd.Period("-".join(match.groups()), freq="M")
        layer = load_building_footprints(path)
        validate_geometries(layer)
        if layer.empty and "Id" not in layer:
            layer["Id"] = pd.Series(dtype=object)
        check_building_ids(layer, id_column="Id")
        if layer.empty and layer.crs is None:
            layer = layer.set_crs(4326)
        layer = layer.to_crs(4326)
        layers[period] = layer.set_index("Id")
    return layers


def reference_presence(
    layers: dict[pd.Period, gpd.GeoDataFrame],
) -> dict[pd.Period, set]:
    """Fill isolated annotation gaps using the original neighboring labels."""
    observed = {period: set(layer.index) for period, layer in layers.items()}
    return {
        period: ids | (observed.get(period - 1, set()) & observed.get(period + 1, set()))
        for period, ids in observed.items()
    }


def analyze_reference_changes(
    layers: dict[pd.Period, gpd.GeoDataFrame], start: str, end: str,
    target_crs: CRS, *, study_area: BaseGeometry,
) -> gpd.GeoDataFrame:
    """Build the shared change layer for maps and aggregation."""
    t1, t2 = (pd.Period(period, freq="M") for period in (start, end))
    presence = reference_presence(layers)
    first_seen = {}
    last_seen = {}
    for period in sorted(presence):
        for building_id in presence[period]:
            first_seen.setdefault(building_id, period)
            last_seen[building_id] = period

    def endpoint_shapes(period: pd.Period) -> dict[object, BaseGeometry]:
        observed = layers[period].geometry.to_crs(target_crs).to_dict()
        restored = presence[period] - observed.keys()
        if restored:
            previous = layers[period - 1].loc[list(restored)].geometry.to_crs(target_crs)
            observed.update(previous.items())
        return {
            building_id: shape for building_id, shape in observed.items()
            if study_area.covers(shape.representative_point())
        }

    shapes_t1, shapes_t2 = endpoint_shapes(t1), endpoint_shapes(t2)
    positions_t1 = {key: i for i, key in enumerate(shapes_t1)}
    positions_t2 = {key: i for i, key in enumerate(shapes_t2)}
    records = []
    geometry_t1 = []
    geometry_t2 = []
    for building_id in first_seen:
        a = shapes_t1.get(building_id)
        b = shapes_t2.get(building_id)
        if a is not None and b is not None:
            candidate = "unchanged"
            supported = True
        elif b is not None:
            candidate = "new"
            first = first_seen[building_id]
            supported = first > t1 and first - 1 in presence and all(
                building_id in presence.get(first + offset, ())
                for offset in range(3)
            )
        elif a is not None:
            candidate = "removed"
            first_absent = last_seen[building_id] + 1
            supported = first_absent <= t2 and all(
                first_absent + offset in presence for offset in range(3)
            )
        else:
            continue

        category = candidate if supported else "uncertain"
        row = _change_record(
            positions_t1.get(building_id), positions_t2.get(building_id), a, b, category
        )
        row.update(building_id=building_id, candidate_type=candidate,
                   quality_status="not_checked", period_t1=start, period_t2=end,
                   restored_t1=a is not None and building_id not in layers[t1].index,
                   restored_t2=b is not None and building_id not in layers[t2].index)
        if not supported:
            row["area_change_m2"] = None
            row["area_t1_m2" if a is None else "area_t2_m2"] = None
        records.append(row)
        geometry_t1.append(a)
        geometry_t2.append(b)

    result = gpd.GeoDataFrame(
        records,
        columns=[*CHANGE_COLUMNS, "building_id", "quality_status", "period_t1",
                 "period_t2", "restored_t1", "restored_t2"],
        geometry="geometry", crs=target_crs,
    )
    for column in ("id_t1", "id_t2"):
        result[column] = pd.array(result[column], dtype="Int64")
    result["geometry_t1"] = gpd.GeoSeries(geometry_t1, crs=target_crs)
    result["geometry_t2"] = gpd.GeoSeries(geometry_t2, crs=target_crs)
    return result
