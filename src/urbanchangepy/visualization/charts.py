"""Visualize monthly urban development indicators."""

import matplotlib.pyplot as plt
import pandas as pd
from matplotlib.axes import Axes
from matplotlib.ticker import FuncFormatter, MaxNLocator


def plot_endpoint_counts(monthly: pd.DataFrame) -> Axes:
    """Compare building counts at the first and last observation."""
    first, last = monthly["building_count"].iloc[[0, -1]]
    periods = monthly["period"].iloc[[0, -1]]
    delta = last - first
    change = f"Net change: {delta:+,.0f}" if delta else "Net change: 0"
    if first:
        change += f"  ({delta / first:+.2%})"

    _, ax = plt.subplots(figsize=(6, 4.5), layout="constrained")
    bars = ax.bar([0, 1], [first, last], width=0.52, color=["#64748b", "#238b57"])
    ax.set_xticks([0, 1], periods)
    ax.bar_label(bars, labels=[f"{first:,.0f}", f"{last:,.0f}"], padding=5, fontweight="bold")
    ax.set_ylim(0, max(1, first, last) * 1.18)
    ax.set_ylabel("Buildings")
    ax.set_title(change, fontsize=11, color="#475569")
    ax.figure.suptitle("Building counts at the two endpoints", fontweight="bold")
    ax.yaxis.set_major_locator(MaxNLocator(integer=True))
    ax.yaxis.set_major_formatter(FuncFormatter(lambda value, _: f"{value:,.0f}"))
    ax.set_axisbelow(True)
    ax.grid(axis="y", alpha=0.2)
    ax.spines[["top", "right"]].set_visible(False)
    return ax


def plot_monthly_events(
    monthly: pd.DataFrame, changes: pd.DataFrame, *, reference_ids: bool
) -> Axes:
    """Plot supported and uncertain events separately by comparison month."""
    events = monthly.dropna(subset=["new_count", "removed_count"])
    positions = range(len(events))
    _, ax = plt.subplots(figsize=(max(8, len(events) * 0.45), 4.5))
    ax.bar(positions, events["new_count"], color="#238b57",
           label="Addition candidates" if reference_ids else "Additions")
    ax.bar(positions, -events["removed_count"], color="#c74c4c",
           label="Removal candidates" if reference_ids else "Removals")
    if {"period_t2", "candidate_type", "change_type"}.issubset(changes.columns):
        uncertain = changes.loc[changes["change_type"].eq("uncertain")]
        counts = uncertain.groupby(["period_t2", "candidate_type"]).size().unstack(fill_value=0)
        for category, column, direction, color, label in (
            ("new", "new_count", 1, "#238b57", "Suspected additions"),
            ("removed", "removed_count", -1, "#c74c4c", "Suspected removals"),
        ):
            if category in counts:
                values = events["period"].map(counts[category]).fillna(0)
                ax.bar(positions, direction * values, bottom=direction * events[column],
                       color="white", edgecolor=color, hatch="///", label=label)
        if "modified" in counts:
            values = events["period"].map(counts["modified"]).fillna(0)
            affected = values.gt(0)
            ax.scatter(values.reset_index(drop=True).index[affected.to_numpy()],
                       values[affected], marker="D", color="#a16207",
                       label="Suspected footprint modifications", zorder=3)
    ax.axhline(0, color="#475569", linewidth=0.8)
    ax.set_xticks(list(positions), events["period"], rotation=45, ha="right")
    ax.yaxis.set_major_locator(MaxNLocator(integer=True))
    ax.yaxis.set_major_formatter(FuncFormatter(lambda value, _: f"{abs(value):,.0f}"))
    ax.set_ylabel("Buildings")
    ax.set_title("Monthly building change candidates" if reference_ids else "Monthly building changes")
    ax.legend()
    ax.set_axisbelow(True)
    ax.grid(axis="y", alpha=0.2)
    ax.figure.tight_layout()
    return ax


def plot_temporal_trend(
    monthly: pd.DataFrame,
    column: str = "building_count",
    ax: Axes | None = None,
) -> Axes:
    """Draw a monthly time series and return its Matplotlib axes."""
    if monthly.empty or not {"period", column}.issubset(monthly.columns):
        raise ValueError("Monthly period and selected indicator are required")
    if ax is None:
        _, ax = plt.subplots(figsize=(10, 4.5))
    x = pd.to_datetime(monthly["period"], format="%Y-%m")
    ax.plot(x, monthly[column], marker="o", markersize=3)
    if column == "building_count":
        endpoints = [(0, 6, "left")]
        if len(monthly) > 1:
            endpoints.append((-1, -6, "right"))
        ax.margins(y=0.15)
        for position, offset, alignment in endpoints:
            count = monthly[column].iloc[position]
            if pd.notna(count):
                ax.annotate(f"{count:,.0f}", (x.iloc[position], count),
                            xytext=(offset, 8), textcoords="offset points",
                            ha=alignment, va="bottom")
    ax.set_title("Monthly urban development")
    ax.set_xlabel("Observation month")
    ax.set_ylabel(column.replace("_", " "))
    ax.grid(axis="y", alpha=0.25)
    ax.figure.autofmt_xdate()
    ax.figure.tight_layout()
    return ax
