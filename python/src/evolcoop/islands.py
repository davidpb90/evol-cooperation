"""The island structure (thesis 2.2.2): four well-mixed islands of equal size n.

Inside every island a Moran process runs (thesis 2.3.2): each step one individual is chosen
to reproduce with probability proportional to its fitness and one individual, chosen
uniformly at random (possibly the parent), dies and is replaced by the offspring. Every step
one random individual of each island migrates along the ring 1 -> 2 -> 3 -> 4 -> 1; the four
moves happen at once and each migrant takes the place its counterpart left, so island sizes
never change.

Because each island is well mixed, its state is fully described by its number of
cooperators. States are integer arrays of shape ``(..., 4)``; leading axes form an ensemble
(for example one island system per (s, t) grid point) updated in one vectorised step.

Two fitness modes:

* ``game``: individuals play everyone else on their island with the payoff matrix
  ``[[1, s], [t, 0]]``; fitness is the average payoff. Payoffs can be negative (s < 0), so the
  birth weight is the payoff minus the smallest matrix entry (the worst possible payoff
  becomes weight 0). If every weight on an island is 0, the parent is chosen uniformly.
* ``relative``: the thesis's shortcut (2.3.2): cooperators on island k have a fixed relative
  fitness r_k and defectors have fitness 1 (the classic constant-fitness Moran process).
"""

from __future__ import annotations

from dataclasses import dataclass

import numpy as np

N_ISLANDS = 4


def random_counts(shape, size: int, density: float, rng: np.random.Generator) -> np.ndarray:
    """Cooperator counts when every individual cooperates independently with ``density``."""
    return rng.binomial(size, density, size=(*shape, N_ISLANDS)).astype(np.int64)


def game_fitness(n_coop, size: int, s, t):
    """Average payoff of a C and of a D in a well-mixed island (no self-interaction)."""
    nc = np.asarray(n_coop, dtype=float)
    nd = size - nc
    f_c = (1.0 * (nc - 1) + s * nd) / (size - 1)
    f_d = (t * nc + 0.0 * (nd - 1)) / (size - 1)
    return f_c, f_d


def game_birth_weights(n_coop, size: int, s, t):
    """Birth weights for the game mode: payoff shifted so the worst matrix entry is 0."""
    f_c, f_d = game_fitness(n_coop, size, s, t)
    floor = np.minimum(np.minimum(0.0, s), np.minimum(1.0, t))
    # The formula gives out-of-range values for a strategy that is absent (n_C = 0 or n_D = 0);
    # its weight is then multiplied by zero anyway, so clipping at 0 changes nothing else.
    return np.maximum(f_c - floor, 0.0), np.maximum(f_d - floor, 0.0)


def moran_step(n_coop, size: int, w_c, w_d, rng: np.random.Generator) -> np.ndarray:
    """One birth-death event on every island: birth proportional to weight, death uniform."""
    nc = np.asarray(n_coop)
    total = w_c * nc + w_d * (size - nc)
    with np.errstate(invalid="ignore", divide="ignore"):
        p_birth_c = np.where(total > 0, w_c * nc / np.where(total > 0, total, 1), nc / size)
    birth_c = rng.random(nc.shape) < p_birth_c
    death_c = rng.random(nc.shape) < nc / size
    return nc + birth_c.astype(np.int64) - death_c.astype(np.int64)


def migrate(n_coop, size: int, rng: np.random.Generator) -> np.ndarray:
    """Ring migration 1 -> 2 -> 3 -> 4 -> 1: one random individual leaves each island at once."""
    nc = np.asarray(n_coop)
    leaving_c = (rng.random(nc.shape) < nc / size).astype(np.int64)
    arriving_c = np.roll(leaving_c, 1, axis=-1)
    return nc - leaving_c + arriving_c


@dataclass
class IslandRun:
    times: np.ndarray  # step index of each record
    densities: np.ndarray  # (records, *ensemble, 4) cooperator density per island
    final_density: np.ndarray  # (*ensemble,) whole-population density, mean of last records
    final_island_density: np.ndarray  # (*ensemble, 4)


def run(
    n_coop,
    size: int,
    steps: int,
    rng: np.random.Generator,
    *,
    mode: str = "game",
    s=None,
    t=None,
    relative_fitness=None,
    record_every: int = 1,
    average_last: int = 20,
) -> IslandRun:
    """Run ``steps`` Moran + migration steps (one birth-death per island per step).

    ``mode="game"`` needs ``s`` and ``t`` (broadcast against the ensemble axes plus a trailing
    island axis, e.g. shape ``(G, 1)``); ``mode="relative"`` needs ``relative_fitness`` of
    shape ``(4,)`` (or broadcastable to the state).
    """
    if mode == "game":
        if s is None or t is None:
            raise ValueError("game mode needs s and t")
    elif mode == "relative":
        if relative_fitness is None:
            raise ValueError("relative mode needs relative_fitness")
        r = np.asarray(relative_fitness, dtype=float)
    else:
        raise ValueError(f"unknown mode {mode!r}")

    nc = np.asarray(n_coop, dtype=np.int64).copy()
    times, records = [0], [nc / size]
    for k in range(1, steps + 1):
        if mode == "game":
            w_c, w_d = game_birth_weights(nc, size, s, t)
        else:
            w_c, w_d = r, 1.0
        nc = moran_step(nc, size, w_c, w_d, rng)
        nc = migrate(nc, size, rng)
        if k % record_every == 0 or k == steps:
            times.append(k)
            records.append(nc / size)
    dens = np.asarray(records)
    last = dens[-average_last:]
    return IslandRun(
        times=np.asarray(times),
        densities=dens,
        final_density=last.mean(axis=(0, -1)),
        final_island_density=last.mean(axis=0),
    )
