"""Draw building change categories on a map."""

import geopandas as gpd
import matplotlib.pyplot as plt
from matplotlib.axes import Axes
from matplotlib.patches import Patch

CHANGE_COLORS = {
    "unchanged": "#9ca3af",
    "new": "#238b57",
    "removed": "#c74c4c",
    "modified": "#dfa13a",
    "uncertain": "#8064a2",
}

REFERENCE_COLORS = {
    category: CHANGE_COLORS[category]
    for category in ("unchanged", "new", "removed", "uncertain")
}

REFERENCE_LABELS = {
    "unchanged": "Present at both dates",
    "new": "New candidate (3 months present)",
    "removed": "Removal candidate (3 months absent)",
    "uncertain": "Insufficient ID history",
}


def plot_change_map(
    changes: gpd.GeoDataFrame, ax: Axes | None = None, *,
    reference_ids: bool = False, title: str | None = None,
) -> Axes:
    """Plot the active geometry and return the Matplotlib axes."""
    colors = REFERENCE_COLORS if reference_ids else CHANGE_COLORS
    if "change_type" not in changes or not changes["change_type"].isin(
        colors
    ).all():
        raise ValueError("Invalid change categories")
    if ax is None:
        _, ax = plt.subplots(figsize=(9, 8))
    for label, color in colors.items():
        layer = changes[changes["change_type"] == label]
        if not layer.empty:
            layer.plot(ax=ax, color=color, linewidth=0.15, edgecolor="white")
    ax.legend(handles=[
        Patch(facecolor=color, label=REFERENCE_LABELS[label] if reference_ids else label.title())
        for label, color in colors.items()
    ])
    ax.set_title(title or ("Building changes from reference IDs" if reference_ids else "Building changes"))
    ax.set_aspect("equal")
    ax.set_axis_off()
    return ax
