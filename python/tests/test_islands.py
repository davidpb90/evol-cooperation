import numpy as np
import pytest

from evolcoop import islands


def test_moran_step_keeps_counts_in_range_and_changes_by_at_most_one():
    rng = np.random.default_rng(0)
    n = 50
    nc = rng.integers(0, n + 1, size=(200, 4))
    for _ in range(500):
        w_c, w_d = islands.game_birth_weights(nc, n, -0.3, 1.4)
        new = islands.moran_step(nc, n, w_c, w_d, rng)
        assert (np.abs(new - nc) <= 1).all()
        assert ((new >= 0) & (new <= n)).all()  # population size n is conserved
        nc = new


def test_moran_absorbing_states():
    rng = np.random.default_rng(1)
    n = 10
    nc = np.array([[0, n, 0, n]])
    w_c, w_d = islands.game_birth_weights(nc, n, 0.5, 0.5)
    np.testing.assert_array_equal(islands.moran_step(nc, n, w_c, w_d, rng), nc)


def test_migration_conserves_sizes_and_total_cooperators():
    rng = np.random.default_rng(2)
    n = 30
    nc = rng.integers(0, n + 1, size=(300, 4))
    for _ in range(200):
        new = islands.migrate(nc, n, rng)
        assert ((new >= 0) & (new <= n)).all()
        np.testing.assert_array_equal(new.sum(-1), nc.sum(-1))
        assert (np.abs(new - nc) <= 1).all()
        nc = new


def test_migration_follows_the_ring():
    rng = np.random.default_rng(3)
    n = 5
    nc = np.array([n, 0, 0, 0])  # island 1 all C, others all D
    new = islands.migrate(nc, n, rng)
    np.testing.assert_array_equal(new, [n - 1, 1, 0, 0])  # a C moved 1 -> 2, a D moved 4 -> 1


def test_game_fitness_well_mixed():
    n = 11
    f_c, f_d = islands.game_fitness(np.array([6]), n, -0.5, 1.5)
    assert f_c[0] == pytest.approx((5 * 1 + 5 * -0.5) / 10)
    assert f_d[0] == pytest.approx(6 * 1.5 / 10)


def test_birth_weights_non_negative():
    nc = np.arange(0, 21)
    w_c, w_d = islands.game_birth_weights(nc, 20, -0.9, 0.1)
    assert (w_c >= 0).all() and (w_d >= 0).all()


def test_prisoners_dilemma_defectors_win_in_well_mixed_islands():
    rng = np.random.default_rng(4)
    n = 25
    nc = islands.random_counts((20,), n, 0.5, rng)
    res = islands.run(nc, n, 4000, rng, s=-0.5, t=1.5, record_every=100)
    assert res.final_density.mean() < 0.05


def test_relative_mode_favours_fitter_cooperators():
    rng = np.random.default_rng(5)
    n = 25
    nc = islands.random_counts((20,), n, 0.5, rng)
    res = islands.run(nc, n, 4000, rng, mode="relative", relative_fitness=[3.0] * 4)
    assert res.final_density.mean() > 0.95


def test_island_run_reproducible():
    def go(seed):
        rng = np.random.default_rng(seed)
        nc = islands.random_counts((3,), 16, 0.5, rng)
        return islands.run(nc, 16, 300, rng, s=0.2, t=1.2).densities

    np.testing.assert_array_equal(go(9), go(9))
