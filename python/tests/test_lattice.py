import numpy as np
import pytest

from evolcoop import lattice
from evolcoop.games import threshold


def single(L, sites):
    x = np.zeros((L, L), dtype=bool)
    for i, j in sites:
        x[i, j] = True
    return x


def test_offsets_are_the_eight_moore_neighbours():
    assert len(lattice.NEIGHBOUR_OFFSETS) == 8
    assert (0, 0) not in lattice.NEIGHBOUR_OFFSETS
    assert len(set(lattice.NEIGHBOUR_OFFSETS)) == 8


@pytest.mark.parametrize("pos", [(0, 0), (3, 4), (6, 6)])
def test_single_cooperator_is_seen_by_exactly_eight_sites_on_the_torus(pos):
    L = 7
    nc = lattice.cooperating_neighbours(single(L, [pos]))
    assert nc.sum() == 8
    assert nc[pos] == 0  # self excluded
    for di, dj in lattice.NEIGHBOUR_OFFSETS:
        assert nc[(pos[0] + di) % L, (pos[1] + dj) % L] == 1


def test_all_cooperators_have_eight_cooperating_neighbours():
    nc = lattice.cooperating_neighbours(np.ones((5, 5), dtype=bool))
    assert (nc == 8).all()


def test_neighbour_count_matches_explicit_loop():
    rng = np.random.default_rng(0)
    x = rng.random((9, 11)) < 0.4
    nc = lattice.cooperating_neighbours(x)
    L1, L2 = x.shape
    for i in range(L1):
        for j in range(L2):
            expected = sum(x[(i + di) % L1, (j + dj) % L2] for di, dj in lattice.NEIGHBOUR_OFFSETS)
            assert nc[i, j] == expected


def test_fitness_values():
    s, t = -0.4, 1.6
    x = single(6, [(2, 2), (2, 3)])  # two adjacent cooperators
    f = lattice.fitness(x, s, t)
    assert f[2, 2] == pytest.approx((1 + 7 * s) / 8)  # C with 1 C neighbour
    assert f[1, 2] == pytest.approx(2 * t / 8)  # D touching both
    assert f[0, 0] == 0.0  # D with no C neighbour


def test_threshold_rule_on_hand_built_grid():
    s, t = 0.0, 1.0  # u = 0.5
    x = single(6, [(2, 2), (2, 3)])
    new = lattice.threshold_step(x, s, t)
    # C with 1/8 < 0.5 switches; D with 2 C neighbours has f = 2/8 < 0.5 and switches;
    # every D has f <= 2/8 < u, so every site flips.
    np.testing.assert_array_equal(new, ~x)


def test_threshold_rule_keeps_full_cooperation():
    x = np.ones((5, 5), dtype=bool)
    np.testing.assert_array_equal(lattice.threshold_step(x, 0.5, 1.5), x)  # f = 1 >= u = 0.75


def test_threshold_rule_strict_inequality():
    # A C with all-C neighbours has f = 1; with u = 1 (s + t = 3 is outside the sweep but
    # tests the boundary) f < u is false, so it keeps cooperating.
    x = np.ones((4, 4), dtype=bool)
    assert threshold(1.0, 2.0) == 1.0
    np.testing.assert_array_equal(lattice.threshold_step(x, 1.0, 2.0), x)


def test_threshold_equals_herz_sign_rule_with_theta_a():
    rng = np.random.default_rng(1)
    x = rng.random((3, 16, 16)) < 0.5
    s = np.array([-0.3, 0.2, 0.7])[:, None, None]
    t = np.array([1.4, 0.6, 1.1])[:, None, None]
    np.testing.assert_array_equal(
        lattice.threshold_step(x, s, t), lattice.herz_sign_step(x, s, t, threshold(s, t))
    )


def test_best_neighbour_copies_strictly_fitter_neighbour():
    s, t = -0.2, 1.5
    x = single(7, [(3, 3)])  # lone C among D: f_C = s < 0; D next to it earns t / 8 > 0
    new = lattice.best_neighbour_step(x, s, t)
    assert not new[3, 3]  # C copies a fitter D
    assert not new.any()


def test_best_neighbour_tie_keeps_own_strategy():
    # Lone C among D with s = t / 8: the C earns 8 s / 8 = s, each adjacent D earns t / 8 = s.
    # Around the C every site sees a best C and a best D of equal fitness, so nobody moves.
    t = 0.8
    x = single(9, [(4, 4)])
    np.testing.assert_array_equal(lattice.best_neighbour_step(x, t / 8, t), x)
    # A slightly lower s breaks the tie in favour of D: the C is replaced.
    assert not lattice.best_neighbour_step(x, t / 8 - 0.01, t).any()


def test_best_neighbour_spreads_fitter_cooperator_block():
    s, t = 0.5, 0.5  # Harmony: cooperators always fitter here
    x = np.zeros((9, 9), dtype=bool)
    x[3:6, 3:6] = True
    new = lattice.best_neighbour_step(x, s, t)
    assert new.sum() > x.sum()
    assert new[x].all()


def test_herz_noisy_large_beta_matches_sign_rule():
    rng = np.random.default_rng(2)
    x = rng.random((16, 16)) < 0.5
    s, t = 0.3, 1.3
    theta = 0.17  # avoids p = 0 exactly
    det = lattice.herz_sign_step(x, s, t, theta)
    noisy = lattice.herz_noisy_step(x, s, t, theta, beta=1e6, rng=rng)
    np.testing.assert_array_equal(det, noisy)


def test_cluster_index():
    x = np.ones((4, 4), dtype=bool)
    assert lattice.cluster_index(x) == 1.0
    assert np.isnan(lattice.cluster_index(np.zeros((4, 4), dtype=bool)))
    x = single(6, [(1, 1)])
    assert lattice.cluster_index(x) == 0.0
    x = single(6, [(1, 1), (1, 2)])
    assert lattice.cluster_index(x) == pytest.approx(1 / 8)


def test_period_two_detection():
    a = np.zeros((4, 4), dtype=bool)
    b = ~a
    window = [a, b, a, b, a]
    assert lattice.blinking_fraction(window) == 1.0
    assert lattice.dynamics_kind(window) == 1
    assert lattice.dynamics_kind([a, a, a]) == 0
    assert lattice.blinking_fraction([a, a, a]) == 0.0


def test_threshold_rule_all_defectors_blink():
    # all-D: f = 0 < u for s + t > -1, so everyone switches to C; all-C then stays (f = 1 >= u)
    x = np.zeros((6, 6), dtype=bool)
    res = lattice.run(x, 0.1, 1.1, "threshold", steps=4)
    assert res.densities[1] == 1.0
    assert res.kind == 0


def test_run_is_reproducible_with_seed():
    def go(seed):
        rng = np.random.default_rng(seed)
        x = lattice.random_state((2, 20, 20), 0.5, rng)
        s = np.array([-0.2, 0.4])[:, None, None]
        t = np.array([1.3, 0.8])[:, None, None]
        return lattice.run(x, s, t, "best_neighbour", steps=10).densities

    np.testing.assert_array_equal(go(5), go(5))
    assert not np.array_equal(go(5), go(6))


def test_threshold_tie_keeps_strategy_despite_rounding():
    # Cell centre (s, t) with t = s + 1: a D with 4 cooperating neighbours has f = 4t/8 = u
    # exactly, which floating point rounds below u; the tie must keep the strategy.
    s = -1 + 0.5 * 2 / 41
    t = 0.5 * 2 / 41
    x = np.zeros((7, 7), dtype=bool)
    x[2, 2] = x[2, 4] = x[4, 2] = x[4, 4] = True  # (3, 3) is D with 4 C neighbours
    assert lattice.fitness(x, s, t)[3, 3] * 1 == pytest.approx(threshold(s, t))
    assert not lattice.threshold_step(x, s, t)[3, 3]


def test_run_with_too_few_steps_reports_unknown_oscillation():
    x = np.zeros((2, 6, 6), dtype=bool)
    res = lattice.run(x, 0.1, 1.1, "threshold", steps=1)
    assert np.isnan(res.blinking).all()
    assert (res.kind == -1).all()
    assert res.densities.shape == (2, 2)
