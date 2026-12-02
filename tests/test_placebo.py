import numpy as np

from ct.placebo import distribution, percentile

P = np.exp(np.cumsum(np.random.default_rng(5).normal(0, 0.04, 500))) * 100
B = np.zeros(491, bool)
B[::5] = True       # 20% trigger rate


def test_distribution_shape():
    d = distribution(P, B, 1.0, reps=200)
    assert d.shape == (200,)


def test_placebo_mean_near_zero():
    d = distribution(P, B, 1.0, reps=2000)
    assert abs(d.mean()) < 0.01


def test_percentile_bounds():
    d = np.arange(100, dtype=float)
    assert percentile(50.0, d) == 0.5


def test_distribution_is_seeded():
    a = distribution(P, B, 1.0, reps=50, seed=7)
    b = distribution(P, B, 1.0, reps=50, seed=7)
    assert np.array_equal(a, b)


def test_percentile_extremes():
    d = np.arange(100, dtype=float)
    assert percentile(-1.0, d) == 0.0
    assert percentile(1000.0, d) == 1.0
