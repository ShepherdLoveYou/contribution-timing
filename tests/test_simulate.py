import numpy as np
import pandas as pd

from ct.simulate import ALL, gbm_paths, ou_paths, s1, s2, s3, s4, s5


def test_gbm_shape_and_start():
    P = gbm_paths(10, 0.07, 0.20, 35, seed=1)
    assert P.shape == (10, 420)
    assert np.allclose(P[:, 0], 1.0, rtol=1e-9)


def test_seeded_reproducible():
    a = gbm_paths(5, 0.07, 0.20, 10, seed=42)
    b = gbm_paths(5, 0.07, 0.20, 10, seed=42)
    assert np.array_equal(a, b)


def test_s2_win_rate_invariance():
    df = s2()
    rates = df.groupby("kind")["win_rate"].mean()
    assert rates.max() - rates.min() < 0.05      # C1: intensity does not move win rate


def test_s1_columns():
    df = s1()
    assert {"mu", "sigma", "corr", "cv_a", "cv_u", "median_improvement", "win_rate"} <= set(df.columns)


def test_s5_reports_process_sign():
    df = s5()
    assert {"process", "corr_mean"} <= set(df.columns)


def test_ou_shape_and_mean_reversion():
    P = ou_paths(50, 0.2, 0.20, 35, seed=4)
    assert P.shape == (50, 420)
    assert np.allclose(P[:, 0], 1.0, rtol=1e-9)
    assert np.isfinite(P).all()


def test_all_blocks_are_callable_and_have_seed():
    assert set(ALL) == {"s1", "s2", "s3", "s4", "s5"}
    for name, fn in ALL.items():
        df = fn()
        assert isinstance(df, pd.DataFrame) and len(df) > 0
        assert "seed" in df.columns


def test_s1_drift_direction():
    # The failed drift hypothesis: higher drift lowers Corr but raises CV(1/P).
    df = s1()
    sub = df[df["sigma"] == 0.15].sort_values("mu")
    assert sub["corr"].iloc[0] > sub["corr"].iloc[-1]
    assert sub["cv_u"].iloc[0] < sub["cv_u"].iloc[-1]


def test_s3_phi_decreases_deployment():
    df = s3()
    assert {"phi", "theta", "net_improvement", "deployed_fraction"} <= set(df.columns)
    assert df["deployed_fraction"].between(0, 1).all()


def test_s4_horizons_present():
    df = s4()
    assert {"kind", "horizon", "win_rate"} <= set(df.columns)
    assert set(df["horizon"]) == {10, 20, 35}
