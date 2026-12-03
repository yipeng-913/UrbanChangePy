from geopandas import GeoDataFrame
from shapely.geometry.base import BaseGeometry


def calculate_iou(shape_t1: BaseGeometry, shape_t2: BaseGeometry) -> float:
    """Return the IoU of two geometries in the same CRS.

    The inputs are the footprints from the earlier and later time steps.
    Their union must have positive area.
    """
    overlap = shape_t1.intersection(shape_t2).area
    union = shape_t1.union(shape_t2).area
    if union <= 0:
        raise ValueError("The geometries must have a positive union area.")
    return overlap / union


def match_buildings(
    footprints_t1: GeoDataFrame,
    footprints_t2: GeoDataFrame,
    iou_threshold: float = 0.5,
) -> list[tuple[int, int, float]]:
    """Match building footprints one-to-one in descending IoU order.

    The two input tables must contain valid footprints in the same CRS.
    Only candidate pairs with IoU at or above iou_threshold are considered.

    Return a list of (T1 row position, T2 row position, IoU) tuples.
    Row positions are zero-based.
    """
    if not 0 <= iou_threshold <= 1:
        raise ValueError("The IoU threshold must be between 0 and 1.")

    if footprints_t1.crs is None or footprints_t2.crs is None:
        raise ValueError("Both footprint tables must have a CRS.")

    if footprints_t1.crs != footprints_t2.crs:
        raise ValueError("Both footprint tables must use the same CRS.")

    spatial_index = footprints_t2.sindex
    candidate_pairs = []

    for position_t1, shape_t1 in enumerate(footprints_t1.geometry):
        positions_t2 = spatial_index.query(shape_t1, predicate="intersects")

        for position_t2 in positions_t2:
            shape_t2 = footprints_t2.geometry.iloc[position_t2]
            score = calculate_iou(shape_t1, shape_t2)

            if score >= iou_threshold:
                candidate_pairs.append((score, position_t1, int(position_t2)))

    # Give higher-IoU pairs first choice when they share a footprint.
    candidate_pairs.sort(reverse=True)

    matches = []
    used_t1 = set()
    used_t2 = set()

    for score, position_t1, position_t2 in candidate_pairs:
        if position_t1 in used_t1 or position_t2 in used_t2:
            continue

        matches.append((position_t1, position_t2, score))
        used_t1.add(position_t1)
        used_t2.add(position_t2)

    return matches