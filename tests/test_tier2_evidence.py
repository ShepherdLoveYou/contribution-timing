import pandas as pd


def test_fetch_report_has_60_ok_rows():
    df = pd.read_csv("results/tables/t0_fetch.csv")
    assert (df["status"] == "ok").sum() >= 60


def test_tier2_cross_section_at_least_40():
    df = pd.read_csv("results/tier2/tables/t1_series.csv")
    assert len(df) >= 40
