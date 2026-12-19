import itertools

import numpy as np
import pytest

from evolcoop import games


def test_payoff_matrix():
    np.testing.assert_array_equal(games.payoff_matrix(-0.5, 1.5), [[1, -0.5], [1.5, 0]])


@pytest.mark.parametrize("s,t", [(-0.9, 0.1), (0.3, 1.7), (0.0, 1.0), (0.99, 1.99)])
def test_herz_decomposition_reproduces_matrix(s, t):
    h = games.herz(s, t)
    m = games.payoff_matrix(s, t)
    x = {0: 1, 1: -1}  # row/column 0 = C (X = +1), 1 = D (X = -1)
    for i, j in itertools.product((0, 1), repeat=2):
        assert games.herz_payoff(x[i], x[j], h) == pytest.approx(m[i, j])


def test_herz_coefficients_identities():
    s, t = 0.2, 1.3
    h = games.herz(s, t)
    assert h.a == pytest.approx((1 + s + t) / 4)  # a is the mean entry = threshold u
    assert h.a == pytest.approx(games.threshold(s, t))
    assert h.a + h.b + h.c + h.d == pytest.approx(1)  # R
    assert h.a + h.b - h.c - h.d == pytest.approx(s)  # S
    assert h.a - h.b - h.c + h.d == pytest.approx(t)  # T
    assert h.a - h.b + h.c - h.d == pytest.approx(0)  # P


@pytest.mark.parametrize(
    "s,t,name",
    [(-0.5, 1.5, "PD"), (0.5, 1.5, "HD"), (-0.5, 0.5, "SH"), (0.5, 0.5, "HG")],
)
def test_game_region(s, t, name):
    assert games.game_region(s, t) == name


def test_zero_crossings_formulas():
    s, t, theta = 0.2, 1.3, 0.1
    m0c, m0d = games.zero_crossings(s, t, theta)
    h = games.herz(s, t)
    # p[C] = n (a + b - theta + (c + d) m) vanishes at m0[C]; same for p[D]
    assert h.a + h.b - theta + (h.c + h.d) * m0c == pytest.approx(0)
    assert h.a - h.b - theta + (h.d - h.c) * m0d == pytest.approx(0)


@pytest.mark.parametrize(
    "r,s,t,p,theta,expected",
    [
        # m0[C] = (R + S - 2 theta) / (S - R), m0[D] = (T + P - 2 theta) / (P - T)
        (1, 0, 0, 1, 0.25, "1"),  # R>S, P>T, m0C = -0.5 < m0D = 0.5
        (0, 1, 1, 0, 0.25, "2"),  # S>R, T>P, m0C = 0.5 > m0D = -0.5
        (0, 1, 1, 0, 0.75, "3"),  # S>R, T>P, m0C = -0.5 < m0D = 0.5
        (1, 0, 0, 1, 0.75, "4"),  # R>S, P>T, m0C = 0.5 > m0D = -0.5
        (0, 1, 0, 2, 0.25, "5a"),  # S>R, P>T, m0C = 0.5 < m0D = 0.75
        (1, 0, 0.5, 0, 0.25, "5b"),  # R>S, T>P, m0C = -0.5 < m0D = 0
        (1, 0, 0.5, 0, -0.25, "6a"),  # R>S, T>P, m0C = -1.5 > m0D = -2
        (0, 1, 0, 2, -0.25, "6b"),  # S>R, P>T, m0C = 1.5 > m0D = 1.25
    ],
)
def test_game_classes_on_known_points(r, s, t, p, theta, expected):
    assert games.game_class(s, t, theta, r=r, p=p) == expected


def test_only_classes_5b_and_6a_in_the_st_plane():
    # With R = 1 > S = s and T = t > P = 0 everywhere in the sweep, only 5b / 6a can occur.
    for s in np.linspace(-0.95, 0.95, 9):
        for t in np.linspace(0.05, 1.95, 9):
            assert games.game_class(s, t, games.threshold(s, t)) in {"5b", "6a", None}


def test_degenerate_class_is_none():
    assert games.game_class(1.0, 0.5, 0.3) is None  # R = S: flat line


def test_conditions_with_theta_equal_a():
    # theta = a: (3.9) reduces to s + t <= -1, impossible for t > 0, s > -1
    s, t = np.meshgrid(np.linspace(-0.99, 0.99, 50), np.linspace(0.01, 1.99, 50))
    theta = games.threshold(s, t)
    assert not games.clusters_coexist(s, t, theta).any()
    # (3.12) at theta = a: s + t - 1 >= 2 |t - s|
    expected = s + t - 1 >= 2 * np.abs(t - s) - 1e-12
    np.testing.assert_array_equal(games.isolated_survive(s, t, theta), expected)
    # (3.10) at theta = a: 1 - s - t >= |3 s - 3 t + 5|
    expected = 1 - s - t >= np.abs(3 * s - 3 * t + 5) - 1e-12
    np.testing.assert_array_equal(games.borders_stable(s, t, theta), expected)


def test_clusters_coexist_iff_theta_le_p():
    # a - theta + c = (R + P)/2 - theta, b + d = (R - P)/2, so (3.9) <=> theta <= P = 0
    assert games.clusters_coexist(0.3, 1.2, 0.0)
    assert not games.clusters_coexist(0.3, 1.2, 0.01)
    # equality case holds on the whole plane despite rounding
    s, t = np.meshgrid(np.linspace(-0.99, 0.99, 41), np.linspace(0.01, 1.99, 41))
    assert games.clusters_coexist(s, t, 0.0).all()
