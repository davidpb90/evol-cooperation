import numpy as np

from evolcoop import network


def test_initial_weights_complete_graph():
    w = network.initial_weights(5, 2)
    assert w.shape == (2, 5, 5)
    assert (np.diagonal(w, axis1=1, axis2=2) == 0).all()
    assert w.sum() == 2 * 5 * 4


def test_partners_never_self_and_follow_weights():
    rng = np.random.default_rng(0)
    w = network.initial_weights(6)
    w[0, 0, :] = [0, 100, 1e-9, 1e-9, 1e-9, 1e-9]
    idx = network.choose_partners(w, 2000, rng)
    assert (idx[0, np.arange(6)] != np.arange(6)[:, None]).all()
    assert (idx[0, 0] == 1).mean() > 0.99


def test_weights_stay_positive_off_diagonal():
    rng = np.random.default_rng(1)
    state = rng.random((1, 30)) < 0.5
    w = network.initial_weights(30)
    s = np.array([[-0.9]])
    t = np.array([[1.9]])
    for _ in range(30):
        state, w, _ = network.step(state, w, s, t, rng, eps=1e-3)
        off = w[0][~np.eye(30, dtype=bool)]
        assert (off >= 1e-3).all()
        assert (np.diag(w[0]) == 0).all()


def test_reinforcement_adds_own_payoff():
    rng = np.random.default_rng(2)
    state = np.array([[True, True]])  # two cooperators: every game pays 1
    w = network.initial_weights(2)
    state2, w2, f = network.step(state, w, 0.0, 1.5, rng, k=3)
    np.testing.assert_allclose(w2[0], [[0, 4], [4, 0]])
    np.testing.assert_allclose(f, [[1, 1]])
    assert state2.all()  # f = 1 >= u


def test_network_run_reproducible():
    def go(seed):
        rng = np.random.default_rng(seed)
        state = rng.random((2, 40)) < 0.5
        s = np.array([[-0.2], [0.4]])
        t = np.array([[1.3], [0.7]])
        return network.run(state, s, t, 15, rng).densities

    np.testing.assert_array_equal(go(1), go(1))


def test_blinking_unknown_before_four_steps():
    rng = np.random.default_rng(3)
    state = rng.random((2, 20)) < 0.5
    res = network.run(state, np.array([[0.1], [0.2]]), np.array([[1.1], [1.2]]), 2, rng)
    assert np.isnan(res.blinking).all()
    res0 = network.run(state, np.array([[0.1], [0.2]]), np.array([[1.1], [1.2]]), 0, rng)
    assert np.isnan(res0.blinking).all()
