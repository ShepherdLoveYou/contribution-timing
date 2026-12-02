import numpy as np
import pytest

from ct.rules import RULE_KINDS, below_ma, cv_a_closed_form, degenerate, schedule

P = np.exp(np.cumsum(np.random.default_rng(1).normal(0, 0.04, 400))) * 100
L = 10


@pytest.mark.parametrize("kind", RULE_KINDS)
def test_mean_normalized(kind):
    a = schedule(P, L, kind)
    assert abs(a.mean() - 1.0) < 1e-12


@pytest.mark.parametrize("kind", RULE_KINDS)
def test_no_nan(kind):
    assert not np.isnan(schedule(P, L, kind)).any()


@pytest.mark.parametrize("kind", RULE_KINDS)
def test_length_matches_warmup_slice(kind):
    assert len(schedule(P, L, kind)) == len(P) - L + 1


def test_lo2012_zeros_above():
    a = schedule(P, L, "lo2012")
    b = below_ma(P, L)[L - 1:]
    assert np.all(a[~b] == 0.0)
    # the {0, 2} family normalised: 2b / mean(2b) == b / mean(b)
    assert np.allclose(a, b / b.mean())


def test_cv_a_matches_closed_form():
    a = schedule(P, L, "r2")
    p = below_ma(P, L)[L - 1:].mean()
    assert abs(a.std() / a.mean() - cv_a_closed_form(p, 1.0)) < 1e-12


@pytest.mark.parametrize("d", [0.5, 1.0, 2.0, 3.0])
def test_cv_a_peaks_at_one_over_two_plus_d(d):
    ps = np.linspace(0.01, 0.99, 2000)
    vals = cv_a_closed_form(ps, d)
    assert abs(ps[int(np.argmax(vals))] - 1.0 / (2.0 + d)) < 0.005


def test_cv_a_vanishes_at_both_ends():
    assert cv_a_closed_form(0.0, 1.0) == 0.0
    assert cv_a_closed_form(1.0, 1.0) == 0.0


def test_degenerate_p_flagged():
    assert degenerate(0.02) and degenerate(0.97)
    assert not degenerate(0.30)


def test_below_ma_warmup_false():
    b = below_ma(P, L)
    assert not b[: L - 1].any()
    assert len(b) == len(P)
