"""Figure styling: a light theme and a dark theme made for the website (#1c1a17 background).

Every figure is saved as PNG (200 dpi, i.e. 2x the 100 dpi layout) and SVG, once per theme;
dark-theme files get a ``-dark`` suffix and a transparent background with light text.
"""

from __future__ import annotations

from collections.abc import Callable
from contextlib import contextmanager
from pathlib import Path

import matplotlib

matplotlib.use("Agg")

import matplotlib.pyplot as plt  # noqa: E402
from matplotlib.colors import ListedColormap  # noqa: E402

THEMES = {
    "light": {
        "text": "#1f1d1a",
        "muted": "#5c574e",
        "grid": "#d9d4ca",
        "background": "#ffffff",
        "transparent": False,
        # categorical, fixed order (validated reference palette, light steps)
        "series": ["#257de0", "#f47230", "#00b894", "#f2a600"],
    },
    "dark": {
        "text": "#ede6d6",
        "muted": "#b3ab9b",
        "grid": "#4a463f",
        "background": "#1c1a17",
        "transparent": True,
        "series": ["#338ced", "#e76624", "#00a888", "#d28e05"],
    },
}

# Lattice snapshots: cividis end points, defector dark blue, cooperator yellow.
STRATEGY_CMAP = ListedColormap(["#00204c", "#ffe945"])
DENSITY_CMAP = "viridis"
SECONDARY_CMAP = "cividis"


@contextmanager
def theme(name: str):
    th = THEMES[name]
    rc = {
        "figure.dpi": 100,
        "savefig.dpi": 200,
        "font.size": 10,
        "axes.titlesize": 11,
        "axes.labelsize": 10,
        "text.color": th["text"],
        "axes.labelcolor": th["text"],
        "axes.edgecolor": th["muted"],
        "xtick.color": th["muted"],
        "ytick.color": th["muted"],
        "xtick.labelcolor": th["text"],
        "ytick.labelcolor": th["text"],
        "axes.facecolor": "none" if th["transparent"] else th["background"],
        "figure.facecolor": "none" if th["transparent"] else th["background"],
        "savefig.facecolor": "none" if th["transparent"] else th["background"],
        "savefig.transparent": th["transparent"],
        "axes.spines.top": False,
        "axes.spines.right": False,
        "axes.grid": False,
        "grid.color": th["grid"],
        "grid.linewidth": 0.6,
        "legend.frameon": False,
        "lines.linewidth": 2.0,
        "svg.fonttype": "none",
        "font.family": "sans-serif",
        "font.sans-serif": ["DejaVu Sans"],
        "image.interpolation": "nearest",
    }
    with plt.rc_context(rc):
        yield th


def save_all(draw: Callable[[dict], plt.Figure], out_dir: Path, name: str) -> list[Path]:
    """Call ``draw(theme)`` once per theme and save PNG + SVG for each."""
    out_dir.mkdir(parents=True, exist_ok=True)
    written = []
    for th_name in THEMES:
        with theme(th_name) as th:
            fig = draw(th)
            suffix = "" if th_name == "light" else "-dark"
            for ext in ("png", "svg"):
                path = out_dir / f"{name}{suffix}.{ext}"
                kw = (
                    {"metadata": {"Date": None}}
                    if ext == "svg"
                    else {"metadata": {"Software": None}}
                )
                fig.savefig(path, bbox_inches="tight", **kw)
                written.append(path)
            plt.close(fig)
    return written


def mark_game_regions(ax, th: dict, *, labels: bool = True) -> None:
    """Dashed lines s = 0 and t = 1 and the four game names in the corners."""
    ax.axvline(0, color=th["text"], lw=0.8, ls=(0, (4, 3)), alpha=0.8)
    ax.axhline(1, color=th["text"], lw=0.8, ls=(0, (4, 3)), alpha=0.8)
    if not labels:
        return
    box = {"boxstyle": "round,pad=0.2", "fc": th["background"], "ec": "none", "alpha": 0.75}
    for x, y, text in ((-0.5, 1.5, "PD"), (0.5, 1.5, "HD"), (-0.5, 0.5, "SH"), (0.5, 0.5, "HG")):
        ax.text(x, y, text, ha="center", va="center", fontsize=9, color=th["text"], bbox=box)


def st_axes(ax) -> None:
    ax.set_xlim(-1, 1)
    ax.set_ylim(0, 2)
    ax.set_xlabel("s  (sucker's payoff S)")
    ax.set_ylabel("t  (temptation T)")
    ax.set_xticks([-1, -0.5, 0, 0.5, 1])
    ax.set_yticks([0, 0.5, 1, 1.5, 2])
    ax.set_aspect("equal")
