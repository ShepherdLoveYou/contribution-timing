"""The manuscript must describe the measured Tier-2 panel, not an imagined one."""

from __future__ import annotations

import importlib.util
import re
from pathlib import Path

import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
MD = (ROOT / "paper" / "main.md").read_text(encoding="utf-8")

SPEC = importlib.util.spec_from_file_location("make_paper", ROOT / "scripts" / "make_paper.py")
mp = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(mp)


def test_false_rate_limit_sentence_gone():
    assert "before the API rate limit reset" not in MD
    assert "Neither series is present" not in MD


def test_fetch_account_does_not_claim_first_pass_or_retry():
    # t0_fetch.csv has no attempt or HTTP column and fetch_eodhd.py retries
    # silently, so neither claim can be audited from the recorded data.
    assert "on the first pass" not in MD
    assert "no retry fired" not in MD
    assert "no symbol backfilled" in MD


def test_kospi_and_nikkei_are_estimated_or_explained():
    assert "{{cell:t1_series:N225:improvement}}" in MD
    assert "{{cell:t1_series:KS11:improvement}}" in MD
    assert "pre-registered counterexample" not in MD


def test_every_reference_has_a_year():
    block = MD.split("## References", 1)[1].split("## Appendix A", 1)[0]
    entries = [l for l in block.splitlines() if l.strip()]
    assert len(entries) >= 9
    assert all(re.search(r"\b(19|20)\d{2}\b", l) for l in entries)


def test_abstract_reports_measured_count():
    abstract = MD.split("## Abstract", 1)[1].split("## 1. Introduction", 1)[0]
    assert "{{csvstat:t1_series:nrows}}" in abstract
    assert mp.resolve("csvstat:t1_series:nrows") == "54"


def test_named_extremes_match_csv():
    df = pd.read_csv(ROOT / "results" / "tier2" / "tables" / "t1_series.csv")
    best = str(df.loc[df["improvement"].idxmax(), "symbol"])
    worst = str(df.loc[df["improvement"].idxmin(), "symbol"])
    for symbol in (best, worst):
        token = "{{cell:t1_series:" + symbol + ":improvement}}"
        assert re.search(re.escape(token) + r"\s*\([^)]*" + re.escape(symbol), MD), symbol


def test_negative_tail_names_match_csv():
    # §6 also names the two remaining negative series (MXX and HSI). Each must
    # be a cell token that resolves to the CSV value, so a renamed or stale
    # token fails here instead of printing a number that no longer matches.
    df = pd.read_csv(ROOT / "results" / "tier2" / "tables" / "t1_series.csv")
    for symbol in ("MXX", "HSI"):
        token = "{{cell:t1_series:" + symbol + ":improvement}}"
        assert token in MD, symbol
        expected = mp.fmt(df.loc[df["symbol"].astype(str) == symbol, "improvement"].iloc[0])
        assert mp.resolve(token[2:-2]) == expected, symbol
        # The sentence calls them negative, so the resolved value must be too.
        assert expected.startswith("-"), symbol


def test_fetch_audit_copies_are_byte_identical():
    # verify_panel.py writes results/tables/t0_fetch.csv; run_all.py copies it
    # into the output tier. The two audit copies must not drift.
    canonical = ROOT / "results" / "tables" / "t0_fetch.csv"
    tier2 = ROOT / "results" / "tier2" / "tables" / "t0_fetch.csv"
    assert canonical.is_file() and tier2.is_file()
    assert canonical.read_bytes() == tier2.read_bytes()


def test_falsified_robustness_claims_are_absent():
    # Three-series v0.1.0 claims that the 54-series panel disproves.
    for phrase in (
        "does not reverse the sign of the signal",
        "does not flip",
        "moves magnitude but not the sign pattern",
        "are lower than total-return improvements would be",
    ):
        assert phrase not in MD, phrase


def test_robustness_counts_resolve_from_csv(monkeypatch):
    t2b = pd.read_csv(ROOT / "results" / "tier2" / "tables" / "t2b_dividend.csv")
    pairs = {
        (str(symbol), str(convention)): float(improvement)
        for symbol, convention, improvement in
        t2b[["symbol", "convention", "improvement"]].itertuples(index=False, name=None)
    }
    symbols = sorted({symbol for symbol, _ in pairs})
    expected = {
        "sign_flip": sum(
            (pairs[(s, "price")] > 0) != (pairs[(s, "adj")] > 0) for s in symbols
        ),
        "adj_lt_price": sum(pairs[(s, "adj")] < pairs[(s, "price")] for s in symbols),
        "adj_gt_price": sum(pairs[(s, "adj")] > pairs[(s, "price")] for s in symbols),
        "adj_eq_price": sum(pairs[(s, "adj")] == pairs[(s, "price")] for s in symbols),
        "adj_ge_price": sum(pairs[(s, "adj")] >= pairs[(s, "price")] for s in symbols),
    }
    # Guard against a condition silently counting the wrong population.
    assert expected["adj_lt_price"] + expected["adj_gt_price"] + expected["adj_eq_price"] == len(symbols)
    assert expected["adj_ge_price"] == expected["adj_gt_price"] + expected["adj_eq_price"]
    for condition, value in expected.items():
        token = f"countif:t2b_dividend:{condition}"
        assert "{{" + token + "}}" in MD, token
        assert mp.resolve(token) == str(value), token

    t3 = pd.read_csv(ROOT / "results" / "tier2" / "tables" / "t3_families.csv")
    flips = sum(
        len(set((group["improvement"] > 0).tolist())) > 1
        for _, group in t3.groupby("symbol")
    )
    token = "countif:t3_families:sign_flip_symbols"
    assert "{{" + token + "}}" in MD
    assert mp.resolve(token) == str(flips)

    for table in ("t2b_dividend", "t3_families"):
        token = f"nunique:{table}:symbol"
        assert "{{" + token + "}}" in MD
        assert mp.resolve(token) == str(pd.read_csv(
            ROOT / "results" / "tier2" / "tables" / f"{table}.csv")["symbol"].nunique())

    # Tier-1 fallback: an absent table counts as zero and a missing cell is n/a.
    monkeypatch.delitem(mp.DATA, "t2b_dividend")
    assert mp.resolve("countif:t2b_dividend:adj_lt_price") == "0"
    assert mp.resolve("cellif:t2b_dividend:symbol:EEM:convention:adj:improvement") == "n/a"


def test_flip_cases_are_bound_to_csv_cells():
    t2b = pd.read_csv(ROOT / "results" / "tier2" / "tables" / "t2b_dividend.csv")
    flip_symbols = [
        str(symbol) for symbol, group in t2b.groupby("symbol")
        if (float(group.loc[group["convention"] == "price", "improvement"].iloc[0]) > 0)
        != (float(group.loc[group["convention"] == "adj", "improvement"].iloc[0]) > 0)
    ]
    assert "EEM" in flip_symbols
    assert "EEM" in MD
    eem_values = {}
    for convention in ("price", "adj"):
        token = f"cellif:t2b_dividend:symbol:EEM:convention:{convention}:improvement"
        assert "{{" + token + "}}" in MD, token
        value = float(t2b.loc[(t2b["symbol"] == "EEM")
                             & (t2b["convention"] == convention), "improvement"].iloc[0])
        assert mp.resolve(token) == mp.fmt(value), token
        eem_values[convention] = value
    assert (eem_values["price"] > 0) != (eem_values["adj"] > 0)

    t3 = pd.read_csv(ROOT / "results" / "tier2" / "tables" / "t3_families.csv")
    mixed = [
        str(symbol) for symbol, group in t3.groupby("symbol")
        if len(set((group["improvement"] > 0).tolist())) > 1
    ]
    assert "KS11" in mixed
    assert "KOSPI (KS11)" in MD
    kospi_values = {}
    for kind in ("continuous", "r2"):
        token = f"cellif:t3_families:symbol:KS11:kind:{kind}:improvement"
        assert "{{" + token + "}}" in MD, token
        value = float(t3.loc[(t3["symbol"] == "KS11") & (t3["kind"] == kind),
                             "improvement"].iloc[0])
        assert mp.resolve(token) == mp.fmt(value), token
        kospi_values[kind] = value
    assert (kospi_values["continuous"] > 0) != (kospi_values["r2"] > 0)
