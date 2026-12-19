"""Two-strategy symmetric games in the (s, t) plane (thesis chapters 1.4, 2.1 and 3).

Payoff matrix for the row player (thesis eq. 2.1, Roca, Cuesta & Sanchez 2009)::

         C   D
    C    1   s        R = 1, S = s
    D    t   0        T = t, P = 0

swept over -1 < s < 1 and 0 < t < 2.

Herz (1994) rewrites the payoff with X = +1 (cooperate) / -1 (defect) as
``f(X_i, X_j) = a + b X_i + c X_i X_j + d X_j`` (thesis eq. 3.2).
"""

from __future__ import annotations

from dataclasses import dataclass

import numpy as np

R, P = 1.0, 0.0

GAME_NAMES = {
    "PD": "Prisoner's Dilemma",
    "HD": "Hawk-Dove (Snowdrift)",
    "SH": "Stag Hunt",
    "HG": "Harmony",
}


def payoff_matrix(s: float, t: float) -> np.ndarray:
    """Row-player payoff matrix ``[[R, S], [T, P]] = [[1, s], [t, 0]]``."""
    return np.array([[R, s], [t, P]], dtype=float)


def game_region(s: float, t: float) -> str:
    """Name of the quadrant: PD (t>1, s<0), HD (t>1, s>0), SH (t<1, s<0), HG (t<1, s>0).

    Points on the borders s = 0 or t = 1 are assigned to the quadrant with s >= 0 / t >= 1
    (they are degenerate games of both neighbouring types).
    """
    if t >= 1:
        return "HD" if s >= 0 else "PD"
    return "HG" if s >= 0 else "SH"


def threshold(s, t):
    """Threshold of the analytic rule: the mean matrix entry u = (1 + s + t) / 4 (thesis 2.3)."""
    return (1.0 + np.asarray(s) + np.asarray(t)) / 4.0


@dataclass(frozen=True)
class Herz:
    """Herz (1994) coefficients (thesis eq. 3.2)."""

    a: float  # mean payoff
    b: float  # > 0: cooperating is better
    c: float  # > 0: copying the opponent is better
    d: float  # > 0: the opponent cooperating is better


def herz(s, t, *, r: float = R, p: float = P) -> Herz:
    """a, b, c, d from (R, S, T, P) = (r, s, t, p). Works element-wise on arrays."""
    s = np.asarray(s, dtype=float)
    t = np.asarray(t, dtype=float)
    return Herz(
        a=(p + s + t + r) / 4,
        b=(-p + s - t + r) / 4,
        c=(p - s - t + r) / 4,
        d=(-p - s + t + r) / 4,
    )


def herz_payoff(xi, xj, h: Herz):
    """f(X_i, X_j) = a + b X_i + c X_i X_j + d X_j with X = +-1."""
    return h.a + h.b * xi + h.c * xi * xj + h.d * xj


# --- Static solutions of the sign rule (thesis 3.2.1) -------------------------------------

# The conditions are non-strict inequalities that hold with equality on whole regions (for
# example (3.9) at theta = 0), so compare with a small tolerance against rounding noise.
_TOL = 1e-12


def clusters_coexist(s, t, theta):
    """Eq. (3.9): large clusters of C and D can both be stable, a - theta + c >= |b + d|."""
    h = herz(s, t)
    return h.a - theta + h.c >= np.abs(h.b + h.d) - _TOL


def borders_stable(s, t, theta):
    """Eq. (3.10): straight and diagonal borders are stable, 4(a - theta) + c >= |4b + d|."""
    h = herz(s, t)
    return 4 * (h.a - theta) + h.c >= np.abs(4 * h.b + h.d) - _TOL


def isolated_survive(s, t, theta):
    """Eq. (3.12): isolated C among D and isolated D among C survive, a - theta - c >= |d - b|."""
    h = herz(s, t)
    return h.a - theta - h.c >= np.abs(h.d - h.b) - _TOL


# --- Game classes (thesis 3.2.2) -----------------------------------------------------------


def zero_crossings(s, t, theta, *, r: float = R, p: float = P):
    """m0[C] = (R + S - 2 theta) / (S - R) and m0[D] = (T + P - 2 theta) / (P - T).

    m is the mean neighbour strategy in [-1, 1]; the payoff of a C (D) changes sign at m0[C]
    (m0[D]). Returns NaN where the line is flat (R = S or P = T).
    """
    s = np.asarray(s, dtype=float)
    t = np.asarray(t, dtype=float)
    with np.errstate(divide="ignore", invalid="ignore"):
        m0c = np.where(s != r, (r + s - 2 * theta) / (s - r), np.nan)
        m0d = np.where(t != p, (t + p - 2 * theta) / (p - t), np.nan)
    return m0c, m0d


CLASS_LABELS = ("1", "2", "3", "4", "5a", "5b", "6a", "6b")


def game_class(s: float, t: float, theta: float, *, r: float = R, p: float = P) -> str | None:
    """Herz class from the slopes (R - S, T - P) and the order of m0[C], m0[D].

    Returns one of ``CLASS_LABELS``, or None for degenerate games (a flat line or m0[C] = m0[D]).
    """
    m0c, m0d = zero_crossings(s, t, theta, r=r, p=p)
    m0c, m0d = float(m0c), float(m0d)
    if np.isnan(m0c) or np.isnan(m0d) or m0c == m0d:
        return None
    c_up = r > s  # slope of p[C] in m is n/2 (R - S)
    d_up = t > p  # slope of p[D] in m is n/2 (T - P)
    c_first = m0c < m0d
    table = {
        (True, False, True): "1",
        (False, True, False): "2",
        (False, True, True): "3",
        (True, False, False): "4",
        (False, False, True): "5a",
        (True, True, True): "5b",
        (True, True, False): "6a",
        (False, False, False): "6b",
    }
    return table[(c_up, d_up, c_first)]
