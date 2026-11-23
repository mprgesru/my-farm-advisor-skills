# pyright: reportMissingImports=false
"""Shared palette, typography, and save helpers for the session dashboard."""

from __future__ import annotations

from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402

INK = "#1f2a24"
MUTED = "#5f6b63"
GRID = "#dce3dd"
PAPER = "#fbfcfb"
NDVI = "#2f7d32"
NDVI_FILL = "#a5d6a7"
RAIN = "#1f6fa8"
RAIN_DARK = "#123f63"
TMAX = "#c0392b"
TMIN = "#2471a3"
TMEAN = "#4d4d4d"
GDD = "#6a4c93"
HEAT = "#e74c3c"
FROST = "#3498db"
ACCENT = "#b9770e"

PANEL_TITLE = 13
PANEL_STAT = 10
AXIS_LABEL = 10.5
TICK = 9.5
CAPTION = 10
PROVENANCE = 8.5


def apply_rc() -> None:
    plt.rcParams.update(
        {
            "font.family": "DejaVu Sans",
            "font.size": 10,
            "axes.facecolor": PAPER,
            "figure.facecolor": "white",
            "axes.edgecolor": MUTED,
            "axes.labelcolor": INK,
            "text.color": INK,
            "xtick.color": MUTED,
            "ytick.color": MUTED,
            "axes.grid": True,
            "grid.color": GRID,
            "grid.linewidth": 0.6,
            "grid.alpha": 0.8,
            "axes.spines.top": False,
            "axes.spines.right": False,
            "legend.frameon": False,
        }
    )


def style_panel(ax, *, show_xlabels: bool = False, ylabel: str | None = None) -> None:
    ax.set_axisbelow(True)
    ax.grid(axis="both", color=GRID, linewidth=0.6, alpha=0.8)
    ax.tick_params(axis="both", labelsize=TICK, length=3)
    ax.tick_params(axis="x", labelbottom=show_xlabels)
    if ylabel:
        ax.set_ylabel(ylabel, fontsize=AXIS_LABEL, color=MUTED, labelpad=6)


def save_figure(fig, out: Path, *, dpi: int = 170) -> Path:
    out.parent.mkdir(parents=True, exist_ok=True)
    fig.savefig(out, dpi=dpi, facecolor="white", bbox_inches="tight", pad_inches=0.18)
    plt.close(fig)
    return out
