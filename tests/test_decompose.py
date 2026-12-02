import numpy as np

from ct.decompose import factors, improvement
from ct.types import Factors


def test_identity_holds_random():
    rng = np.random.default_rng(0)
    a = rng.uniform(0.1, 3.0, 500)
    P = np.exp(np.cumsum(rng.normal(0, 0.04, 500))) * 100
    f = factors(a, P)
    assert abs(f.improvement - f.predicted) < 1e-12


def test_identity_constant_schedule():
    P = np.array([100.0, 101.0, 99.0, 103.0, 98.0])
    a = np.ones(5)
    assert abs(improvement(a, P)) < 1e-15


def test_identity_with_zero_weights():
    # Lo-2012 style schedule: zeros are legitimate
    P = np.array([100.0, 90.0, 95.0, 110.0, 105.0])
    a = np.array([0.0, 2.0, 0.0, 1.0, 2.0])
    f = factors(a, P)
    assert np.isfinite(f.corr) and np.isfinite(f.cv_a)
    assert abs(f.improvement - f.predicted) < 1e-12


def test_sign_equals_corr_sign():
    rng = np.random.default_rng(7)
    for _ in range(50):
        a = rng.uniform(0.1, 3.0, 200)
        P = np.exp(np.cumsum(rng.normal(0, 0.05, 200))) * 50
        f = factors(a, P)
        assert np.sign(f.improvement) == np.sign(f.corr) or abs(f.improvement) < 1e-14
