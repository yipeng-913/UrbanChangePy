"""Evaluate one-to-one geometric matches against reference building IDs."""

from typing import Sequence

from geopandas import GeoDataFrame

# PERSON 1 REUSE: use the existing ID validator with the reference Id field.
from urbanchangepy.preprocessing.vector import check_building_ids

from .building_matching import Match, validate_matches


def evaluate_matching(
    matches: Sequence[Match],
    reference_t1: GeoDataFrame,
    reference_t2: GeoDataFrame,
    id_column: str = "Id",
) -> dict[str, int | float | None]:
    """Return TP, FP, FN, precision, recall and F1 for predicted pairs.

    Args:
        matches: Positional matches generated from the reference geometries.
        reference_t1: Earlier reference labels, in original matcher order.
        reference_t2: Later reference labels, in original matcher order.
        id_column: Unique persistent ID column in labels_match (not labels).

    Returns:
        Counts and metrics; undefined ratios are None. Reference IDs are
        used only for scoring, never for candidate selection or matching.
    """
    # PERSON 1 REUSE: detect missing, blank or duplicate reference IDs.
    check_building_ids(reference_t1, id_column=id_column)
    check_building_ids(reference_t2, id_column=id_column)
    ids_t1 = reference_t1[id_column]
    ids_t2 = reference_t2[id_column]
    validate_matches(matches, len(ids_t1), len(ids_t2))

    reference_ids = set(ids_t1) & set(ids_t2)
    tp = int(sum(ids_t1.iloc[i] == ids_t2.iloc[j] for i, j, _ in matches))
    fp = len(matches) - tp
    fn = len(reference_ids) - tp
    precision = tp / (tp + fp) if tp + fp else None
    recall = tp / (tp + fn) if tp + fn else None
    f1 = 2 * tp / (2 * tp + fp + fn) if 2 * tp + fp + fn else None
    return {
        "tp": tp, "fp": fp, "fn": fn,
        "precision": precision, "recall": recall, "f1": f1,
    }
