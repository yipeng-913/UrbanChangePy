from geopandas import GeoDataFrame


def detect_changes(footprints_t1, footprints_t2, matches):
    """Classify footprint changes using one-to-one matches.

    Both inputs must use the same metre-based projected CRS.
    """
    records = []
    used_t1 = set()
    used_t2 = set()

    for position_t1, position_t2, score in matches:
        shape_t1 = footprints_t1.geometry.iloc[position_t1]
        shape_t2 = footprints_t2.geometry.iloc[position_t2]
        status = "unchanged" if shape_t1.equals(shape_t2) else "modified"

        records.append(
            (position_t1, position_t2, status, shape_t1.area, shape_t2.area,
             score, shape_t2)
        )
        used_t1.add(position_t1)
        used_t2.add(position_t2)

    for position, shape in enumerate(footprints_t1.geometry):
        if position not in used_t1:
            records.append(
                (position, None, "possibly_removed", shape.area, 0.0, None, shape)
            )

    for position, shape in enumerate(footprints_t2.geometry):
        if position not in used_t2:
            records.append(
                (None, position, "possibly_added", 0.0, shape.area, None, shape)
            )

    changes = GeoDataFrame(
        records,
        columns=[
            "january_row", "february_row", "change_type",
            "area_t1_m2", "area_t2_m2", "iou", "geometry",
        ],
        geometry="geometry",
        crs=footprints_t1.crs,
    )
    changes["area_change_m2"] = changes["area_t2_m2"] - changes["area_t1_m2"]
    return changes