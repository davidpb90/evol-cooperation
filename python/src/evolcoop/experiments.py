"""Seeded experiments that write figures (PNG + SVG, light and dark) and CSV/JSON data.

Run everything with ``uv run python -m evolcoop`` (see ``--help``). Each figure ``<name>``
comes with ``<name>.json`` holding every parameter, the seeds and the runtime, and with
CSV data where the figure shows numbers.
"""

from __future__ import annotations

import csv
import json
import platform
import time
from dataclasses import asdict, dataclass
from pathlib import Path

import matplotlib.pyplot as plt
import numpy as np

from . import games, islands, lattice, network
from .plotting import (
    DENSITY_CMAP,
    SECONDARY_CMAP,
    STRATEGY_CMAP,
    mark_game_regions,
    save_all,
    st_axes,
)

MASTER_SEED = 2016

# Representative games for snapshots and time series (one per quadrant).
REPRESENTATIVE = {
    "PD": (-0.25, 1.25),
    "HD": (0.5, 1.5),
    "SH": (-0.5, 0.5),
    "HG": (0.5, 0.5),
}


@dataclass
class Config:
    grid: int = 41  # (s, t) points per axis for lattice and islands
    network_grid: int = 21  # (s, t) points per axis for the network (O(N^2) per run)
    seeds: int = 3
    initial_density: float = 0.5
    # lattice
    L: int = 64
    lattice_steps: int = 150
    snapshot_L: int = 100
    snapshot_steps: tuple[int, ...] = (0, 1, 5, 150)
    timeseries_steps: int = 100
    # islands
    island_size: int = 256  # individuals per island (Java: (L/2)^2 = 256 for L = 32)
    island_generations: int = 200  # one generation = island_size Moran steps
    relative_fitness: tuple[float, float, float, float] = (1.2, 1.0, 0.9, 0.8)
    # network
    network_players: int = 256
    network_k: int = 8
    network_eps: float = 1e-3
    network_steps: int = 150
    # averaging
    average_last: int = 20
    chunk: int = 256  # lattices per vectorised batch (memory bound)

    @classmethod
    def quick(cls) -> Config:
        return cls(
            grid=9,
            network_grid=5,
            seeds=1,
            L=24,
            lattice_steps=30,
            snapshot_L=32,
            snapshot_steps=(0, 1, 5, 30),
            timeseries_steps=30,
            island_size=32,
            island_generations=20,
            network_players=48,
            network_steps=30,
            average_last=6,
        )


def st_grid(n: int) -> tuple[np.ndarray, np.ndarray]:
    """Cell centres of an n x n grid covering -1 < s < 1, 0 < t < 2 (open intervals)."""
    s = -1 + (np.arange(n) + 0.5) * 2 / n
    t = (np.arange(n) + 0.5) * 2 / n
    return s, t


def _rng(*key: int) -> np.random.Generator:
    return np.random.default_rng(np.random.SeedSequence([MASTER_SEED, *key]))


def _write_csv(path: Path, header: list[str], rows) -> None:
    with path.open("w", newline="") as fh:
        w = csv.writer(fh)
        w.writerow(header)
        for row in rows:
            w.writerow([f"{v:.6g}" if isinstance(v, float) else v for v in row])


def _write_json(path: Path, payload: dict) -> None:
    meta = {
        "python": platform.python_version(),
        "numpy": np.__version__,
        "master_seed": MASTER_SEED,
    }
    path.write_text(json.dumps({**payload, "environment": meta}, indent=2, default=list) + "\n")


def _read_csv(path: Path) -> dict[str, np.ndarray]:
    with path.open() as fh:
        rows = list(csv.DictReader(fh))
    text_columns = {"game"}
    return {
        k: np.array([r[k] for r in rows] if k in text_columns else [float(r[k]) for r in rows])
        for k in rows[0]
    }


# --- (s, t) sweeps -------------------------------------------------------------------------

STRUCTURES = {
    "lattice_threshold": "Lattice, threshold rule",
    "lattice_best_neighbour": "Lattice, best neighbour",
    "network_threshold": "Evolving network, threshold rule",
    "islands_game": "Islands, Moran process (game fitness)",
}


def sweep_lattice(cfg: Config, rule: str) -> dict[str, np.ndarray]:
    s_ax, t_ax = st_grid(cfg.grid)
    S, T = np.meshgrid(s_ax, t_ax)  # rows: t, columns: s
    s_flat, t_flat = S.ravel(), T.ravel()
    g = s_flat.size
    out = {k: np.zeros((cfg.seeds, g)) for k in ("density", "cluster", "blinking", "period2")}
    for seed in range(cfg.seeds):
        rng = _rng(1, seed)
        state0 = lattice.random_state((g, cfg.L, cfg.L), cfg.initial_density, rng)
        for lo in range(0, g, cfg.chunk):
            sl = slice(lo, lo + cfg.chunk)
            res = lattice.run(
                state0[sl],
                s_flat[sl, None, None],
                t_flat[sl, None, None],
                rule,
                cfg.lattice_steps,
                average_last=cfg.average_last,
            )
            out["density"][seed, sl] = res.final_density
            out["cluster"][seed, sl] = res.cluster_index
            out["blinking"][seed, sl] = res.blinking
            out["period2"][seed, sl] = res.kind == 1
    return {"s": s_flat, "t": t_flat, **out}


def sweep_network(cfg: Config) -> dict[str, np.ndarray]:
    s_ax, t_ax = st_grid(cfg.network_grid)
    S, T = np.meshgrid(s_ax, t_ax)
    s_flat, t_flat = S.ravel(), T.ravel()
    g = s_flat.size
    out = {k: np.zeros((cfg.seeds, g)) for k in ("density", "cluster", "blinking", "period2")}
    batch = 16
    for seed in range(cfg.seeds):
        rng = _rng(2, seed)
        state0 = rng.random((g, cfg.network_players)) < cfg.initial_density
        for lo in range(0, g, batch):
            sl = slice(lo, lo + batch)
            res = network.run(
                state0[sl],
                s_flat[sl, None],
                t_flat[sl, None],
                cfg.network_steps,
                rng,
                k=cfg.network_k,
                eps=cfg.network_eps,
                average_last=cfg.average_last,
            )
            out["density"][seed, sl] = res.final_density
            out["cluster"][seed, sl] = res.assortment
            out["blinking"][seed, sl] = res.blinking
            out["period2"][seed, sl] = np.nan
    return {"s": s_flat, "t": t_flat, **out}


def sweep_islands(cfg: Config) -> dict[str, np.ndarray]:
    s_ax, t_ax = st_grid(cfg.grid)
    S, T = np.meshgrid(s_ax, t_ax)
    s_flat, t_flat = S.ravel(), T.ravel()
    g = s_flat.size
    n = cfg.island_size
    steps = cfg.island_generations * n
    record_every = n  # once per generation
    out = {
        k: np.full((cfg.seeds, g), np.nan) for k in ("density", "cluster", "blinking", "period2")
    }
    for seed in range(cfg.seeds):
        rng = _rng(3, seed)
        nc = islands.random_counts((g,), n, cfg.initial_density, rng)
        res = islands.run(
            nc,
            n,
            steps,
            rng,
            s=s_flat[:, None],
            t=t_flat[:, None],
            record_every=record_every,
            average_last=cfg.average_last,
        )
        out["density"][seed] = res.final_density
    return {"s": s_flat, "t": t_flat, **out}


def _sweep_rows(data):
    d, c, b, p = data["density"], data["cluster"], data["blinking"], data["period2"]
    with np.errstate(all="ignore"), _quiet():
        stats = (
            d.mean(0),
            d.std(0),
            np.nanmean(c, 0),
            np.nanmean(b, 0),
            np.nanmean(p, 0),
        )
    for i in range(data["s"].size):
        yield [
            float(data["s"][i]),
            float(data["t"][i]),
            games.game_region(data["s"][i], data["t"][i]),
            *(float(x[i]) for x in stats),
        ]


class _quiet:
    def __enter__(self):
        import warnings

        self._w = warnings.catch_warnings()
        self._w.__enter__()
        warnings.simplefilter("ignore", RuntimeWarning)

    def __exit__(self, *exc):
        self._w.__exit__(*exc)


SWEEP_HEADER = [
    "s",
    "t",
    "game",
    "density_mean",
    "density_std",
    "cluster_or_assortment",
    "blinking_fraction",
    "period2_fraction",
]


def run_sweeps(cfg: Config, out: Path, which: list[str]) -> dict[str, float]:
    runtimes = {}
    for key in which:
        t0 = time.perf_counter()
        if key == "lattice_threshold":
            data = sweep_lattice(cfg, "threshold")
        elif key == "lattice_best_neighbour":
            data = sweep_lattice(cfg, "best_neighbour")
        elif key == "network_threshold":
            data = sweep_network(cfg)
        elif key == "islands_game":
            data = sweep_islands(cfg)
        else:
            raise ValueError(key)
        runtimes[key] = time.perf_counter() - t0
        _write_csv(out / f"sweep_{key}.csv", SWEEP_HEADER, _sweep_rows(data))
        params = _sweep_params(cfg, key)
        _write_json(out / f"sweep_{key}.json", {**params, "runtime_s": round(runtimes[key], 1)})
        print(f"  sweep {key}: {runtimes[key]:.0f} s", flush=True)
    return runtimes


def _sweep_params(cfg: Config, key: str) -> dict:
    common = {
        "structure": STRUCTURES[key],
        "initial_density": cfg.initial_density,
        "seeds": cfg.seeds,
        "average_last": cfg.average_last,
        "payoff_matrix": "[[1, s], [t, 0]]",
        "grid_points": "cell centres of an n x n grid on -1<s<1, 0<t<2",
        "columns": {
            "density_mean": "final cooperator density (mean over last steps, then over seeds)",
            "density_std": "standard deviation over seeds",
            "cluster_or_assortment": "lattice: cluster index; network: weight assortment",
            "blinking_fraction": "share of players that flipped at each of the last 4 steps",
            "period2_fraction": "share of seeds whose whole lattice is in a period-2 cycle",
        },
    }
    if key.startswith("lattice"):
        return {
            **common,
            "rule": key.removeprefix("lattice_"),
            "grid": cfg.grid,
            "L": cfg.L,
            "neighbours": 8,
            "steps": cfg.lattice_steps,
            "seed_key": [MASTER_SEED, 1, "seed"],
        }
    if key == "network_threshold":
        return {
            **common,
            "rule": "threshold",
            "grid": cfg.network_grid,
            "players": cfg.network_players,
            "interactions_per_step": cfg.network_k,
            "weight_floor_eps": cfg.network_eps,
            "steps": cfg.network_steps,
            "seed_key": [MASTER_SEED, 2, "seed"],
        }
    return {
        **common,
        "rule": "Moran birth-death per island + ring migration every step",
        "grid": cfg.grid,
        "islands": 4,
        "island_size": cfg.island_size,
        "generations": cfg.island_generations,
        "steps": cfg.island_generations * cfg.island_size,
        "average_last": f"{cfg.average_last} generations",
        "birth_weight": "average payoff minus the smallest matrix entry min(0, s)",
        "seed_key": [MASTER_SEED, 3, "seed"],
    }


def _grid_image(data: dict[str, np.ndarray], col: str) -> np.ndarray:
    n = int(round(np.sqrt(data["s"].size)))
    return data[col].reshape(n, n)  # rows: t ascending, columns: s ascending


def _heat(ax, img, cmap=DENSITY_CMAP, vmin=0.0, vmax=1.0):
    return ax.imshow(
        img, origin="lower", extent=(-1, 1, 0, 2), cmap=cmap, vmin=vmin, vmax=vmax, aspect="equal"
    )


def plot_heatmaps(out: Path) -> list[Path]:
    data = {k: _read_csv(out / f"sweep_{k}.csv") for k in STRUCTURES}

    def draw(th):
        fig, axes = plt.subplots(2, 2, figsize=(9.2, 9.6), constrained_layout=True)
        for ax, (key, title) in zip(axes.ravel(), STRUCTURES.items(), strict=True):
            im = _heat(ax, _grid_image(data[key], "density_mean"))
            mark_game_regions(ax, th)
            st_axes(ax)
            ax.set_title(title)
        cb = fig.colorbar(im, ax=axes, shrink=0.6, label="final cooperator density")
        cb.outline.set_visible(False)
        return fig

    written = save_all(draw, out, "fig_heatmaps")
    for key, title in STRUCTURES.items():

        def draw_one(th, key=key, title=title):
            fig, ax = plt.subplots(figsize=(5.2, 4.6), constrained_layout=True)
            im = _heat(ax, _grid_image(data[key], "density_mean"))
            mark_game_regions(ax, th)
            st_axes(ax)
            ax.set_title(title)
            cb = fig.colorbar(im, ax=ax, label="final cooperator density")
            cb.outline.set_visible(False)
            return fig

        written += save_all(draw_one, out, f"fig_heatmap_{key}")
    return written


def plot_oscillations(out: Path) -> list[Path]:
    data = _read_csv(out / "sweep_lattice_threshold.csv")

    def draw(th):
        fig, axes = plt.subplots(1, 2, figsize=(9.6, 4.6), constrained_layout=True)
        im = _heat(axes[0], _grid_image(data, "blinking_fraction"), cmap=SECONDARY_CMAP)
        axes[0].set_title("Share of sites flipping every step")
        cb = fig.colorbar(im, ax=axes[0], shrink=0.85, label="blinking fraction")
        cb.outline.set_visible(False)
        im2 = _heat(axes[1], _grid_image(data, "period2_fraction"), cmap=SECONDARY_CMAP)
        axes[1].set_title("Whole lattice in a period-2 cycle")
        cb2 = fig.colorbar(im2, ax=axes[1], shrink=0.85, label="share of seeds")
        cb2.outline.set_visible(False)
        for ax in axes:
            mark_game_regions(ax, th)
            st_axes(ax)
        fig.suptitle("Lattice, threshold rule: oscillations at the end of the run")
        return fig

    return save_all(draw, out, "fig_oscillations_lattice_threshold")


def plot_cluster_index(out: Path) -> list[Path]:
    data = {k: _read_csv(out / f"sweep_lattice_{k}.csv") for k in ("threshold", "best_neighbour")}

    def draw(th):
        fig, axes = plt.subplots(1, 2, figsize=(9.6, 4.6), constrained_layout=True)
        for ax, (k, d) in zip(axes, data.items(), strict=True):
            im = _heat(ax, _grid_image(d, "cluster_or_assortment"), cmap=SECONDARY_CMAP)
            mark_game_regions(ax, th)
            st_axes(ax)
            ax.set_title(f"Lattice, {k.replace('_', ' ')}")
        cb = fig.colorbar(im, ax=axes, shrink=0.85, label="cluster index (C neighbours of a C)")
        cb.outline.set_visible(False)
        return fig

    return save_all(draw, out, "fig_cluster_index_lattice")


# --- analytical regions --------------------------------------------------------------------

CONDITIONS = (
    ("(3.9) large C and D clusters coexist", games.clusters_coexist),
    ("(3.10) straight/diagonal borders stable", games.borders_stable),
    ("(3.12) isolated C and isolated D survive", games.isolated_survive),
)


def _theta_value(kind, S, T):
    return games.threshold(S, T) if kind == "a" else np.full_like(S, kind)


def _draw_conditions(ax, th, S, T, theta, *, filled=True):
    """Outline (and optionally fill) each condition; note in the panel where one holds
    everywhere or nowhere in the (s, t) range, since a region boundary cannot show that."""
    handles, notes = [], []
    for (label, fn), color in zip(CONDITIONS, th["series"], strict=False):
        mask = fn(S, T, theta)
        eq = label.split(" ")[0]
        if mask.all():
            notes.append(f"{eq} holds everywhere")
        elif not mask.any():
            notes.append(f"{eq} holds nowhere")
        else:
            m = mask.astype(float)
            if filled:
                ax.contourf(S, T, m, levels=[0.5, 1.5], colors=[color], alpha=0.35)
            ax.contour(S, T, m, levels=[0.5], colors=[color], linewidths=2.0)
        handles.append(plt.Rectangle((0, 0), 1, 1, fc=color, alpha=0.6, ec=color, label=label))
    if notes:
        box = {"boxstyle": "round,pad=0.3", "fc": th["background"], "ec": "none", "alpha": 0.8}
        ax.text(
            -0.96,
            1.96,
            "\n".join(notes),
            ha="left",
            va="top",
            fontsize=8.5,
            color=th["text"],
            bbox=box,
        )
    m0c, m0d = games.zero_crossings(S, T, theta)
    diff = m0c - m0d
    if np.nanmin(diff) < 0 < np.nanmax(diff):
        ax.contour(S, T, diff, levels=[0], colors=[th["text"]], linewidths=1.2, linestyles=":")
        handles.append(
            plt.Line2D([], [], color=th["text"], lw=1.2, ls=":", label="class 5b | 6a boundary")
        )
    return handles


def plot_analytic(out: Path, cfg: Config) -> list[Path]:
    n = 301
    s = np.linspace(-0.999, 0.999, n)
    t = np.linspace(0.001, 1.999, n)
    S, T = np.meshgrid(s, t)
    thetas = (0.0, 0.25, "a")
    titles = {0.0: "θ = 0", 0.25: "θ = 0.25", "a": "θ = a = (1+s+t)/4"}

    def draw(th):
        fig, axes = plt.subplots(1, 3, figsize=(13.5, 5.2), constrained_layout=True)
        for ax, kind in zip(axes, thetas, strict=True):
            handles = _draw_conditions(ax, th, S, T, _theta_value(kind, S, T))
            mark_game_regions(ax, th, labels=False)
            st_axes(ax)
            ax.set_title(titles[kind])
        fig.legend(handles=handles, loc="outside lower center", ncol=2)
        fig.suptitle("Static solutions of the sign rule (Herz 1994; thesis eqs. 3.9, 3.10, 3.12)")
        return fig

    written = save_all(draw, out, "fig_analytic_regions")

    # Overlay on the threshold-rule heatmap (threshold rule == sign rule with theta = a).
    data = _read_csv(out / "sweep_lattice_threshold.csv")

    def draw_overlay(th):
        fig, ax = plt.subplots(figsize=(6.4, 6.2), constrained_layout=True)
        im = _heat(ax, _grid_image(data, "density_mean"))
        handles = _draw_conditions(ax, th, S, T, games.threshold(S, T), filled=False)
        mark_game_regions(ax, th)
        st_axes(ax)
        ax.set_title("Lattice, threshold rule, with analytic regions (θ = a)")
        cb = fig.colorbar(im, ax=ax, shrink=0.8, label="final cooperator density")
        cb.outline.set_visible(False)
        fig.legend(handles=handles, loc="outside lower center", ncol=1)
        return fig

    written += save_all(draw_overlay, out, "fig_analytic_overlay_lattice_threshold")

    # Class map data, for the record.
    rows = []
    for kind in thetas:
        for si in np.linspace(-0.95, 0.95, 39):
            for ti in np.linspace(0.05, 1.95, 39):
                theta = float(_theta_value(kind, np.array(si), np.array(ti)))
                rows.append(
                    [
                        str(kind),
                        float(si),
                        float(ti),
                        theta,
                        int(games.clusters_coexist(si, ti, theta)),
                        int(games.borders_stable(si, ti, theta)),
                        int(games.isolated_survive(si, ti, theta)),
                        games.game_class(si, ti, theta) or "degenerate",
                    ]
                )
    _write_csv(
        out / "analytic_regions.csv",
        ["theta_setting", "s", "t", "theta", "eq3_9", "eq3_10", "eq3_12", "herz_class"],
        rows,
    )
    _write_json(
        out / "fig_analytic_regions.json",
        {
            "thetas": ["0", "0.25", "a = (1+s+t)/4 (equals the threshold rule)"],
            "resolution": n,
            "note": "With theta = a the threshold rule f < u is exactly the sign rule p < 0.",
        },
    )
    return written


# --- snapshots and time series -------------------------------------------------------------


def plot_snapshots(out: Path, cfg: Config) -> list[Path]:
    written = []
    names = list(REPRESENTATIVE)
    for rule in ("threshold", "best_neighbour"):
        snaps = {}
        for gi, name in enumerate(names):
            s, t = REPRESENTATIVE[name]
            rng = _rng(4, gi)
            state = lattice.random_state((cfg.snapshot_L, cfg.snapshot_L), cfg.initial_density, rng)
            step = lattice.RULES[rule]
            keep = {}
            for k in range(max(cfg.snapshot_steps) + 1):
                if k in cfg.snapshot_steps:
                    keep[k] = state
                state = step(state, s, t)
            snaps[name] = keep
        np.savez_compressed(
            out / f"snapshots_lattice_{rule}.npz",
            **{f"{n}_step{k}": v for n, d in snaps.items() for k, v in d.items()},
        )
        _write_json(
            out / f"fig_snapshots_lattice_{rule}.json",
            {
                "rule": rule,
                "L": cfg.snapshot_L,
                "initial_density": cfg.initial_density,
                "points": REPRESENTATIVE,
                "steps_shown": cfg.snapshot_steps,
                "seed_key": [MASTER_SEED, 4, "game index"],
                "colours": {"cooperator": "#ffe945", "defector": "#00204c"},
            },
        )

        def draw(th, snaps=snaps, rule=rule):
            cols = cfg.snapshot_steps
            fig, axes = plt.subplots(
                len(names),
                len(cols),
                figsize=(2.3 * len(cols), 2.45 * len(names)),
                constrained_layout=True,
            )
            for r, name in enumerate(names):
                s, t = REPRESENTATIVE[name]
                for c, k in enumerate(cols):
                    ax = axes[r, c]
                    x = snaps[name][k]
                    ax.imshow(x, cmap=STRATEGY_CMAP, vmin=0, vmax=1)
                    ax.set_xticks([])
                    ax.set_yticks([])
                    for sp in ax.spines.values():
                        sp.set_visible(False)
                    if r == 0:
                        ax.set_title(f"step {k}")
                    ax.set_xlabel(f"ρ = {x.mean():.2f}", fontsize=8, color=th["muted"])
                    if c == 0:
                        ax.set_ylabel(f"{name}\ns={s:g}, t={t:g}")
            handles = [
                plt.Rectangle((0, 0), 1, 1, fc="#ffe945", label="cooperator"),
                plt.Rectangle((0, 0), 1, 1, fc="#00204c", ec=th["muted"], label="defector"),
            ]
            fig.legend(handles=handles, loc="outside lower center", ncol=2)
            fig.suptitle(f"Lattice snapshots, {rule.replace('_', ' ')} rule (L = {cfg.snapshot_L})")
            return fig

        written += save_all(draw, out, f"fig_snapshots_lattice_{rule}")
    return written


def _series_outputs(
    out: Path,
    name: str,
    title: str,
    xname: str,
    xlabel: str,
    keys: list[str],
    labels: list[str],
    dens: np.ndarray,
    params: dict,
) -> list[Path]:
    """Write CSV (mean, min, max over seeds), JSON and the figure (mean over seeds).

    ``dens`` has shape (seeds, records, series). Seed-to-seed spread stays in the CSV; drawing
    it as bands muddied the plot, so only the means are drawn.
    """
    x = np.arange(dens.shape[1])
    mean, lo, hi = dens.mean(0), dens.min(0), dens.max(0)
    header = [xname]
    for k in keys:
        header += [f"{k}_mean", f"{k}_min", f"{k}_max"]
    _write_csv(
        out / f"{name.removeprefix('fig_')}.csv",
        header,
        ([int(i), *(float(v[i, j]) for j in range(len(keys)) for v in (mean, lo, hi))] for i in x),
    )
    _write_json(
        out / f"{name}.json", {**params, "seeds": dens.shape[0], "drawn": "mean over seeds"}
    )

    def draw(th):
        fig, ax = plt.subplots(figsize=(7.4, 4.2), constrained_layout=True)
        for j, (label, color) in enumerate(zip(labels, th["series"], strict=False)):
            ax.plot(x, mean[:, j], color=color, label=label)
        ax.set_ylim(-0.02, 1.02)
        ax.set_xlim(x[0], x[-1])
        ax.set_xlabel(xlabel)
        ax.set_ylabel("cooperator density ρ")
        ax.grid(axis="y")
        ax.legend(loc="upper left", bbox_to_anchor=(1.02, 1), fontsize=9)
        ax.set_title(title)
        return fig

    return save_all(draw, out, name)


def plot_timeseries(out: Path, cfg: Config) -> list[Path]:
    written = []
    keys = list(REPRESENTATIVE)
    labels = [f"{g} (s={s:g}, t={t:g})" for g, (s, t) in REPRESENTATIVE.items()]
    s_arr = np.array([v[0] for v in REPRESENTATIVE.values()])
    t_arr = np.array([v[1] for v in REPRESENTATIVE.values()])
    ng = len(REPRESENTATIVE)
    reps = max(cfg.seeds, 3)
    common = {"initial_density": cfg.initial_density, "points": REPRESENTATIVE}

    for rule in ("threshold", "best_neighbour"):
        dens = []
        for seed in range(reps):
            rng = _rng(5, seed)
            x0 = lattice.random_state((ng, cfg.L, cfg.L), cfg.initial_density, rng)
            res = lattice.run(
                x0, s_arr[:, None, None], t_arr[:, None, None], rule, cfg.timeseries_steps
            )
            dens.append(res.densities)
        written += _series_outputs(
            out,
            f"fig_timeseries_lattice_{rule}",
            f"Lattice, {rule.replace('_', ' ')} rule (L = {cfg.L}, mean of {reps} seeds)",
            "step",
            "step",
            keys,
            labels,
            np.asarray(dens),
            {**common, "rule": rule, "L": cfg.L, "seed_key": [MASTER_SEED, 5, "seed"]},
        )

    dens = []
    for seed in range(reps):
        rng = _rng(6, seed)
        x0 = rng.random((ng, cfg.network_players)) < cfg.initial_density
        res = network.run(
            x0,
            s_arr[:, None],
            t_arr[:, None],
            cfg.timeseries_steps,
            rng,
            k=cfg.network_k,
            eps=cfg.network_eps,
        )
        dens.append(res.densities)
    written += _series_outputs(
        out,
        "fig_timeseries_network_threshold",
        f"Evolving network, threshold rule (N = {cfg.network_players}, mean of {reps} seeds)",
        "step",
        "step",
        keys,
        labels,
        np.asarray(dens),
        {
            **common,
            "players": cfg.network_players,
            "k": cfg.network_k,
            "eps": cfg.network_eps,
            "seed_key": [MASTER_SEED, 6, "seed"],
        },
    )

    n = cfg.island_size
    gen_label = f"generation ({n} Moran steps per island)"
    dens = []
    for seed in range(reps):
        rng = _rng(7, seed)
        nc = islands.random_counts((ng,), n, cfg.initial_density, rng)
        res = islands.run(
            nc,
            n,
            cfg.island_generations * n,
            rng,
            s=s_arr[:, None],
            t=t_arr[:, None],
            record_every=n,
        )
        dens.append(res.densities.mean(-1))
    written += _series_outputs(
        out,
        "fig_timeseries_islands_game",
        f"Islands, game fitness (4 × {n}, mean of {reps} seeds)",
        "generation",
        gen_label,
        keys,
        labels,
        np.asarray(dens),
        {
            **common,
            "island_size": n,
            "islands": 4,
            "generations": cfg.island_generations,
            "seed_key": [MASTER_SEED, 7, "seed"],
        },
    )

    # Relative-fitness mode (the thesis's shortcut): one curve per island.
    r = np.array(cfg.relative_fitness)
    dens = []
    for seed in range(reps):
        rng = _rng(8, seed)
        nc = islands.random_counts((1,), n, cfg.initial_density, rng)
        res = islands.run(
            nc,
            n,
            cfg.island_generations * n,
            rng,
            mode="relative",
            relative_fitness=r,
            record_every=n,
        )
        dens.append(res.densities[:, 0, :])
    written += _series_outputs(
        out,
        "fig_timeseries_islands_relative",
        f"Islands, relative-fitness mode (4 × {n}, mean of {reps} seeds)",
        "generation",
        gen_label,
        [f"island{k + 1}" for k in range(4)],
        [f"island {k + 1} (r = {r[k]:g})" for k in range(4)],
        np.asarray(dens),
        {
            "initial_density": cfg.initial_density,
            "island_size": n,
            "relative_fitness": list(r),
            "generations": cfg.island_generations,
            "seed_key": [MASTER_SEED, 8, "seed"],
        },
    )
    return written


def run_all(cfg: Config, out: Path, *, sweeps: bool = True) -> None:
    out.mkdir(parents=True, exist_ok=True)
    t_all = time.perf_counter()
    runtimes = {}
    if sweeps:
        runtimes.update(run_sweeps(cfg, out, list(STRUCTURES)))
    for name, fn in (
        ("heatmaps", lambda: plot_heatmaps(out)),
        ("oscillations", lambda: plot_oscillations(out)),
        ("cluster_index", lambda: plot_cluster_index(out)),
        ("analytic", lambda: plot_analytic(out, cfg)),
        ("snapshots", lambda: plot_snapshots(out, cfg)),
        ("timeseries", lambda: plot_timeseries(out, cfg)),
    ):
        t0 = time.perf_counter()
        fn()
        runtimes[name] = time.perf_counter() - t0
        print(f"  {name}: {runtimes[name]:.0f} s", flush=True)
    runtimes["plots_total"] = sum(v for k, v in runtimes.items() if k not in STRUCTURES)
    runtimes["total"] = time.perf_counter() - t_all
    timings = {k: round(v, 1) for k, v in runtimes.items()}
    run_file = out / "run.json"
    if not sweeps and run_file.exists():
        # keep the sweep timings of the run that produced the CSVs
        previous = json.loads(run_file.read_text()).get("runtimes_s", {})
        sweep_times = {k: v for k, v in previous.items() if k in STRUCTURES}
        timings = {
            **sweep_times,
            **timings,
            "total": round(sum(sweep_times.values()), 1) + timings["plots_total"],
        }
    _write_json(run_file, {"config": asdict(cfg), "runtimes_s": timings})
