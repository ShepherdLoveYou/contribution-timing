"""The manuscript must build deterministically and report the P2 stop condition."""

from __future__ import annotations

import importlib.util
import os
import re
from pathlib import Path

import pandas as pd
from pypdf import PdfReader

ROOT = Path(__file__).resolve().parents[1]
SPEC = importlib.util.spec_from_file_location("make_paper", ROOT / "scripts" / "make_paper.py")
mp = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(mp)


def test_every_token_resolves():
    text = (ROOT / "paper" / "main.md").read_text(encoding="utf-8")
    tokens = sorted(t for t in set(re.findall(r"\{\{([^}]+)\}\}", text))
                    if not t.startswith(("TABLE:", "FIGURE:")))
    assert tokens, "manuscript has no generated tokens"
    for token in tokens:
        assert "{{" not in mp.resolve(token), f"unresolved token: {token}"


def test_p2_demoted_to_heuristic():
    # The release manuscript is built from results/tier2; the module-level
    # DATA is Tier 1 at import, so read the Tier-2 evidence directly.
    worst = float(pd.read_csv(ROOT / "results" / "tier2" / "tables" / "p2_validation.csv")
                  ["rel_error"].abs().max())
    triggered = worst >= mp.THRESHOLD
    assert ("heuristic" in mp.P2_PARA) == triggered
    assert ("heuristic" in mp.P2_LIMIT) == triggered
    assert ("heuristic" in mp.P2_STATUS) == triggered


def test_cell_token_reads_a_row_and_falls_back_to_na(monkeypatch):
    df = pd.DataFrame({"symbol": ["AAA", "BBB"], "improvement": [0.1, -0.02]})
    monkeypatch.setitem(mp.DATA, "t1_series", df)
    assert mp.resolve("cell:t1_series:BBB:improvement") == mp.fmt(-0.02)
    assert mp.resolve("cell:t1_series:ZZZ:improvement") == "n/a"
    assert mp.resolve("cell:t1_series:AAA:nosuch") == "n/a"


def test_count_token_counts_matching_rows(monkeypatch):
    df = pd.DataFrame({"symbol": ["A", "B", "C"], "kind": ["etf", "etf", "index"]})
    monkeypatch.setitem(mp.DATA, "t1_series", df)
    assert mp.resolve("count:t1_series:kind:etf") == "2"
    assert mp.resolve("count:t1_series:kind:bond") == "0"


def test_nunique_token_counts_distinct_values(monkeypatch):
    df = pd.DataFrame({"symbol": ["A", "B", "C"], "market": ["US", "US", "JP"]})
    monkeypatch.setitem(mp.DATA, "t1_series", df)
    assert mp.resolve("nunique:t1_series:market") == "2"


def test_audit_tables_are_resolvable():
    cleaning = pd.read_csv(ROOT / "results" / "tables" / "t0_cleaning.csv")
    assert mp.resolve("count:t0_cleaning:kept:True") == str(int(cleaning["kept"].sum()))
    fetch = pd.read_csv(ROOT / "results" / "tables" / "t0_fetch.csv")
    assert mp.resolve("count:t0_fetch:status:ok") == str(int((fetch["status"] == "ok").sum()))


def test_pdf_embeds_all_figures(tmp_path, monkeypatch):
    for name in ("f1", "f2", "f3", "f4"):
        assert (mp.FIGURES / f"{name}.png").is_file(), f"missing figure {name}"

    out = tmp_path / "main.pdf"
    monkeypatch.setattr(mp, "OUT", out)
    mp.build()
    assert out.stat().st_size > 40_000
    reader = PdfReader(str(out))
    assert sum(len(page.images) for page in reader.pages) >= 4
    text = "\n".join(page.extract_text() or "" for page in reader.pages)
    assert "{{" not in text, "unresolved template token in PDF"
    for name, title in mp.FIGURE_TITLES.items():
        assert f"Figure F{name[1:]}. {title}" in text


def test_pdf_is_deterministic(tmp_path, monkeypatch):
    out = tmp_path / "main.pdf"
    monkeypatch.setattr(mp, "OUT", out)
    mp.build()
    first = out.read_bytes()
    assert len(first) > 10000
    mp.build()
    assert out.read_bytes() == first


def test_truncation_is_disclosed(monkeypatch):
    cols = mp.TABLE_COLS["t5_windows"]
    df = pd.DataFrame({c: range(100) for c in cols})
    monkeypatch.setitem(mp.DATA, "t5_windows", df)
    rows, total = mp.table_rows("t5_windows", limit=40)
    assert len(rows) == 40 and total == 100
    note = mp.table_note("t5_windows", 40, 100)
    assert "40 of 100" in note and "full table" in note


def test_t1_prints_every_row():
    rows, total = mp.table_rows("t1_series")
    assert len(rows) == total


def test_long_table_is_used():
    from reportlab.platypus import LongTable
    assert isinstance(mp.make_table(["a"], [["1"]]), LongTable)
