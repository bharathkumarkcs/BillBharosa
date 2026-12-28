"""The trade-off chart of BRD 13.3: accepted share across, accuracy of accepted values up,
one line per version as the pass mark moves from 0 to 100."""

from __future__ import annotations

from collections.abc import Mapping, Sequence
from pathlib import Path

import matplotlib

matplotlib.use("Agg")  # no screen needed

import matplotlib.pyplot as plt  # noqa: E402

from evaluation.versions import VERSION_NAMES  # noqa: E402

COLOURS = {"V0": "#8c8c8c", "V1": "#4c78a8", "V2": "#f58518", "V3": "#2a9d4b", "V4": "#7b3fa0"}


def tradeoff_chart(lines: Mapping[str, Sequence[Mapping]], path: Path, title: str,
                   note: str = "") -> Path:
    fig, ax = plt.subplots(figsize=(7.5, 5.2), dpi=120)
    lowest = 100.0
    for version, points in lines.items():
        xy = [(p["accepted_share"], p["accuracy"]) for p in points
              if p["accepted_share"] is not None and p["accuracy"] is not None]
        if not xy:
            continue
        xs, ys = zip(*xy, strict=True)
        lowest = min(lowest, 100 * min(ys))
        ax.plot([100 * x for x in xs], [100 * y for y in ys], marker="o", markersize=3,
                linewidth=1.8, color=COLOURS.get(version), label=f"{version} {VERSION_NAMES[version]}")
    ax.set_xlabel("Accepted share (%)")
    ax.set_ylabel("Accuracy of accepted values (%)")
    ax.set_xlim(0, 100)
    ax.set_ylim(max(0.0, lowest - 2), 100.5)  # accuracy never goes above 100%
    ax.set_title(title, fontsize=11)
    ax.grid(True, alpha=0.3)
    ax.legend(loc="lower left", fontsize=9, frameon=False)
    if note:
        fig.text(0.01, 0.01, note, fontsize=8, color="#b00020")
    fig.tight_layout(rect=(0, 0.03 if note else 0, 1, 1))
    fig.savefig(path)
    plt.close(fig)
    return path
