"""The evolving network (thesis 2.2.3), after Skyrms & Pemantle (2000).

N players start on a complete graph with every weight w_ij = 1 (w_ii = 0). Each step every
player i makes ``k`` interactions; each picks partner j with probability
w_ij / sum_l w_il (with replacement). After an interaction, w_ij grows by i's payoff
(reinforcement of i's own row; the matrix is not symmetric). Fitness is the mean payoff of
i's k games, and strategies then change synchronously with the threshold rule
f < u = (1 + s + t) / 4.

Payoffs can be negative (s < 0), so after every step weights are floored at ``eps`` > 0:
a link can become very unlikely but never impossible, and probabilities stay well defined.

Memory and time are O(N^2) per network; arrays have shape ``(G, N, N)`` for an ensemble of G
networks (for example one per (s, t) point), with ``s`` and ``t`` of shape ``(G, 1)``.
"""

from __future__ import annotations

from dataclasses import dataclass

import numpy as np

from .games import threshold
from .lattice import TIE_TOL


def initial_weights(n_players: int, ensemble: int = 1) -> np.ndarray:
    """Complete graph: all off-diagonal weights 1, diagonal 0."""
    w = np.ones((ensemble, n_players, n_players))
    idx = np.arange(n_players)
    w[:, idx, idx] = 0.0
    return w


def choose_partners(weights: np.ndarray, k: int, rng: np.random.Generator) -> np.ndarray:
    """For every player, k partner indices drawn with probability w_ij / sum_l w_il."""
    cum = np.cumsum(weights, axis=-1)  # (G, N, N)
    u = rng.random((*weights.shape[:-1], k)) * cum[..., -1:]  # (G, N, k)
    # searchsorted per row, vectorised: number of cumulative values <= u
    idx = (cum[..., None, :] <= u[..., :, None]).sum(axis=-1)
    return np.minimum(idx, weights.shape[-1] - 1)


def pair_payoffs(state: np.ndarray, partners: np.ndarray, s, t) -> np.ndarray:
    """Payoff to each player for each of its games against ``partners``."""
    me = state[:, :, None]
    other = state[np.arange(state.shape[0])[:, None, None], partners]
    s = np.asarray(s, dtype=float)[..., None]
    t = np.asarray(t, dtype=float)[..., None]
    return np.where(me, np.where(other, 1.0, s), np.where(other, t, 0.0))


def step(
    state: np.ndarray,
    weights: np.ndarray,
    s,
    t,
    rng: np.random.Generator,
    *,
    k: int = 8,
    eps: float = 1e-3,
) -> tuple[np.ndarray, np.ndarray, np.ndarray]:
    """One round: interactions, reinforcement, threshold update. Returns (state, weights, f)."""
    g, n = state.shape
    partners = choose_partners(weights, k, rng)
    pay = pair_payoffs(state, partners, s, t)  # (G, N, k)
    new_w = weights.copy()
    gi = np.broadcast_to(np.arange(g)[:, None, None], partners.shape)
    ii = np.broadcast_to(np.arange(n)[None, :, None], partners.shape)
    np.add.at(new_w, (gi, ii, partners), pay)
    np.maximum(new_w, eps, out=new_w)
    diag = np.arange(n)
    new_w[:, diag, diag] = 0.0
    fit = pay.mean(axis=-1)
    new_state = state ^ (fit < threshold(s, t) - TIE_TOL)
    return new_state, new_w, fit


def assortment(state: np.ndarray, weights: np.ndarray) -> np.ndarray:
    """Mean share of a cooperator's link weight that points to cooperators (NaN if no C)."""
    to_c = (weights * state[..., None, :]).sum(-1) / weights.sum(-1)
    n_c = state.sum(-1)
    with np.errstate(invalid="ignore", divide="ignore"):
        return np.where(n_c > 0, (to_c * state).sum(-1) / np.maximum(n_c, 1), np.nan)


@dataclass
class NetworkRun:
    densities: np.ndarray  # (steps + 1, G)
    final_state: np.ndarray  # (G, N)
    final_weights: np.ndarray  # (G, N, N)
    final_density: np.ndarray  # (G,) mean over the last ``average_last`` steps
    assortment: np.ndarray  # (G,) of the final state
    blinking: np.ndarray  # (G,) fraction of players flipping at each of the last 4 steps


def run(
    state: np.ndarray,
    s,
    t,
    steps: int,
    rng: np.random.Generator,
    *,
    k: int = 8,
    eps: float = 1e-3,
    average_last: int = 20,
) -> NetworkRun:
    state = np.asarray(state, dtype=bool)
    weights = initial_weights(state.shape[-1], state.shape[0])
    densities = [state.mean(-1)]
    recent = [state]
    for _ in range(steps):
        state, weights, _ = step(state, weights, s, t, rng, k=k, eps=eps)
        densities.append(state.mean(-1))
        recent = [*recent[-4:], state]
    if len(recent) == 5:
        flips = np.ones(state.shape, dtype=bool)
        for prev, cur in zip(recent[:-1], recent[1:], strict=True):
            flips &= prev != cur
        blinking = flips.mean(-1)
    else:  # fewer than 4 steps taken
        blinking = np.full(state.shape[0], np.nan)
    dens = np.asarray(densities)
    return NetworkRun(
        densities=dens,
        final_state=state,
        final_weights=weights,
        final_density=dens[-average_last:].mean(0),
        assortment=assortment(state, weights),
        blinking=blinking,
    )
