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
