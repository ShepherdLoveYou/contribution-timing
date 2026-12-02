import os

import numpy as np
import pandas as pd

from ct.figures import f1_factor_scatter, f2_win_rate, f3_funding, f4_case_panel


def test_f1_writes_file(tmp_path):
    df = pd.DataFrame({"p": np.linspace(.1, .9, 20),
                       "improvement": np.random.default_rng(0).normal(0, .02, 20),
                       "corr": np.linspace(-.2, .4, 20)})
    out = str(tmp_path / "f1.pdf")
    f1_factor_scatter(df, out)
    assert os.path.getsize(out) > 1000
    assert os.path.getsize(out.replace(".pdf", ".png")) > 1000


def test_f2_flat_lines(tmp_path):
    df = pd.DataFrame({"kind": ["r2"] * 3, "horizon": [10, 20, 35], "win_rate": [.8, .8, .8]})
    out = str(tmp_path / "f2.pdf")
    f2_win_rate(df, out)
    assert os.path.getsize(out) > 1000


def test_f3_writes_file(tmp_path):
    df = pd.DataFrame({"phi": [.1, .2, .3, .5] * 2, "theta": [.05] * 4 + [.2] * 4,
                       "net_improvement": np.linspace(.02, -.04, 8)})
    out = str(tmp_path / "f3.pdf")
    f3_funding(df, out)
    assert os.path.getsize(out) > 1000


def test_f4_writes_file(tmp_path):
    df = pd.DataFrame({"symbol": ["A", "B", "C"], "improvement": [.02, -.02, .0],
                       "p": [.4, .5, .45], "corr": [.1, -.1, .0]})
    out = str(tmp_path / "f4.pdf")
    f4_case_panel(df, out)
    assert os.path.getsize(out) > 1000
