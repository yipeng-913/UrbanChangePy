def calculate_iou(shape_t1, shape_t2):
    """Return the intersection area divided by the union area."""
    overlap = shape_t1.intersection(shape_t2).area
    union = shape_t1.union(shape_t2).area
    return overlap / union


def match_buildings(footprints_t1, footprints_t2, iou_threshold=0.5):
    """Return one-to-one matches as (T1 row, T2 row, IoU) tuples.

    Both inputs must contain valid building footprints in the same CRS.
    """
    spatial_index = footprints_t2.sindex
    candidate_pairs = []

    for position_t1, shape_t1 in enumerate(footprints_t1.geometry):
        positions_t2 = spatial_index.query(shape_t1, predicate="intersects")

        for position_t2 in positions_t2:
            shape_t2 = footprints_t2.geometry.iloc[position_t2]
            score = calculate_iou(shape_t1, shape_t2)

            if score >= iou_threshold:
                candidate_pairs.append((score, position_t1, int(position_t2)))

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