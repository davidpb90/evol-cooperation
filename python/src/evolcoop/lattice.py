"""The "simple structure": an L x L periodic lattice (torus) with 8 neighbours (thesis 2.2.1).

States are boolean arrays, ``True`` = cooperator, with shape ``(..., L, L)``; any leading axes
form an ensemble (for example one lattice per (s, t) grid point) that is updated in one
vectorised step. ``s`` and ``t`` broadcast against the leading axes, so pass arrays of shape
``(G, 1, 1)`` for an ensemble of G lattices or plain floats for a single lattice.

Fitness is the average payoff of the 8 games a player plays with its Moore neighbours
(strong selection, thesis 2.1). Every rule here is synchronous.
"""

from __future__ import annotations

from collections import deque
from collections.abc import Callable
from dataclasses import dataclass

import numpy as np

from .games import threshold

N_NEIGHBOURS = 8

# Fitness values are sums of a few matrix entries; on many (s, t) grid points exact ties
# (f = u, or two equally fit players) are rounded either way by floating point. Comparisons
# use this tolerance so that ties are treated as ties, as the rules specify.
TIE_TOL = 1e-9
NEIGHBOUR_OFFSETS = tuple((di, dj) for di in (-1, 0, 1) for dj in (-1, 0, 1) if (di, dj) != (0, 0))


def random_state(shape, density: float, rng: np.random.Generator) -> np.ndarray:
    """Each site is a cooperator independently with probability ``density``."""
    return rng.random(shape) < density


def _box_sum(x: np.ndarray) -> np.ndarray:
    """Sum over the 3 x 3 block around every site (self included), periodic."""
    rows = x + np.roll(x, 1, axis=-1) + np.roll(x, -1, axis=-1)
    return rows + np.roll(rows, 1, axis=-2) + np.roll(rows, -1, axis=-2)


def _box_max(x: np.ndarray) -> np.ndarray:
    """Maximum over the 3 x 3 block around every site (self included), periodic."""
    rows = np.maximum(x, np.maximum(np.roll(x, 1, axis=-1), np.roll(x, -1, axis=-1)))
    return np.maximum(rows, np.maximum(np.roll(rows, 1, axis=-2), np.roll(rows, -1, axis=-2)))


def cooperating_neighbours(state: np.ndarray) -> np.ndarray:
    """Number of cooperators among the 8 neighbours of every site (self excluded)."""
    x = state.astype(np.int16)
    return _box_sum(x) - x


def fitness(state: np.ndarray, s, t) -> np.ndarray:
    """Average payoff over the 8 games: C earns (n_C + (8 - n_C) s) / 8, D earns n_C t / 8."""
    nc = cooperating_neighbours(state).astype(float)
    f_c = (nc + (N_NEIGHBOURS - nc) * s) / N_NEIGHBOURS
    f_d = nc * t / N_NEIGHBOURS
    return np.where(state, f_c, f_d)


def threshold_step(state: np.ndarray, s, t) -> np.ndarray:
    """Analytic rule (thesis 2.3.1): switch strategy iff f < u = (1 + s + t) / 4."""
    return state ^ (fitness(state, s, t) < threshold(s, t) - TIE_TOL)


def best_neighbour_step(state: np.ndarray, s, t) -> np.ndarray:
    """Best-neighbour rule (thesis 2.3.3): adopt the strategy of the fittest of self + 8.

    Ties keep the own strategy: a player switches only if the best player of the other
    strategy in its neighbourhood is strictly fitter than the best of its own strategy.
    """
    f = fitness(state, s, t)
    best_c = _box_max(np.where(state, f, -np.inf))
    best_d = _box_max(np.where(state, -np.inf, f))
    return np.where(
        best_c > best_d + TIE_TOL, True, np.where(best_d > best_c + TIE_TOL, False, state)
    )


def herz_total_payoff(state: np.ndarray, s, t, theta) -> np.ndarray:
    """p_i = sum_j f(X_i, X_j) - n_i theta (thesis eq. 3.3a) with n_i = 8."""
    return N_NEIGHBOURS * (fitness(state, s, t) - theta)


def herz_sign_step(state: np.ndarray, s, t, theta) -> np.ndarray:
    """Sign rule X_i(t+1) = X_i(t) sign[p_i(t)] (eq. 3.5); p_i = 0 keeps the strategy (eq. 3.7).

    With theta = (1 + s + t) / 4 this is exactly ``threshold_step``.
    """
    return state ^ (herz_total_payoff(state, s, t, theta) < -TIE_TOL)


def herz_noisy_step(
    state: np.ndarray, s, t, theta, beta: float, rng: np.random.Generator
) -> np.ndarray:
    """Noisy sign rule (eq. 3.6): P[X_i(t+1) = +-X_i(t)] = (1 +- g[p_i]) / 2, g = tanh(beta p).

    beta -> infinity recovers the deterministic sign rule (except at p = 0, where the noisy
    rule keeps or flips with probability 1/2).
    """
    p_keep = 0.5 * (1.0 + np.tanh(beta * herz_total_payoff(state, s, t, theta)))
    return state ^ (rng.random(state.shape) >= p_keep)


def density(state: np.ndarray) -> np.ndarray:
    """Fraction of cooperators, per lattice."""
    return state.mean(axis=(-2, -1))


def cluster_index(state: np.ndarray) -> np.ndarray:
    """Mean fraction of a cooperator's 8 neighbours that are cooperators (NaN if no C)."""
    nc = cooperating_neighbours(state)
    n_coop = state.sum(axis=(-2, -1))
    links = np.where(state, nc, 0).sum(axis=(-2, -1))
    with np.errstate(invalid="ignore", divide="ignore"):
        return np.where(n_coop > 0, links / (N_NEIGHBOURS * np.maximum(n_coop, 1)), np.nan)


def blinking_fraction(window: list[np.ndarray]) -> np.ndarray:
    """Fraction of sites that flipped at every step of ``window`` (period-2 blinkers).

    ``window`` holds consecutive states, oldest first; at least 3 are needed so that a site
    that flips every step necessarily satisfies x(t) = x(t-2) != x(t-1).
    """
    if len(window) < 3:
        raise ValueError("need at least 3 consecutive states")
    flips = np.ones(window[0].shape, dtype=bool)
    for prev, cur in zip(window[:-1], window[1:], strict=True):
        flips &= prev != cur
    return flips.mean(axis=(-2, -1))


def dynamics_kind(window: list[np.ndarray]) -> np.ndarray:
    """Per lattice, from the last 3 states: 0 = fixed point, 1 = period 2, 2 = neither."""
    x2, x1, x0 = window[-3], window[-2], window[-1]
    fixed = (x0 == x1).all(axis=(-2, -1))
    period2 = (x0 == x2).all(axis=(-2, -1))
    return np.where(fixed, 0, np.where(period2, 1, 2))


RULES: dict[str, Callable[..., np.ndarray]] = {
    "threshold": threshold_step,
    "best_neighbour": best_neighbour_step,
}


@dataclass
class LatticeRun:
    densities: np.ndarray  # (steps + 1, *ensemble) cooperator density after each step
    final_state: np.ndarray  # (*ensemble, L, L)
    final_density: np.ndarray  # mean density over the last ``average_last`` steps
    cluster_index: np.ndarray  # of the final state
    blinking: np.ndarray  # share of sites flipping at every step of the last ``window`` states
    kind: np.ndarray  # 0 fixed point, 1 period 2, 2 other, -1 unknown (fewer than 3 states)


def run(
    state: np.ndarray,
    s,
    t,
    rule: str,
    steps: int,
    *,
    average_last: int = 20,
    window: int = 5,
) -> LatticeRun:
    """Iterate a deterministic synchronous rule from ``state`` for ``steps`` steps."""
    step = RULES[rule]
    densities = [density(state)]
    recent: deque[np.ndarray] = deque([state], maxlen=window)
    for _ in range(steps):
        state = step(state, s, t)
        densities.append(density(state))
        recent.append(state)
    dens = np.asarray(densities)
    recent_list = list(recent)
    if len(recent_list) >= 3:
        blinking, kind = blinking_fraction(recent_list), dynamics_kind(recent_list)
    else:  # too few states to tell (steps < 2 or window < 3)
        blinking = np.full(state.shape[:-2], np.nan)
        kind = np.full(state.shape[:-2], -1)
    return LatticeRun(
        densities=dens,
        final_state=state,
        final_density=dens[-average_last:].mean(axis=0),
        cluster_index=cluster_index(state),
        blinking=blinking,
        kind=kind,
    )
