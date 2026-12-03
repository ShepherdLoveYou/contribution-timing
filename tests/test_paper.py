"""The manuscript must build deterministically and report the P2 stop condition."""

from __future__ import annotations

import importlib.util
import os
import re
import subprocess
import sys
from pathlib import Path

import pandas as pd
import pytest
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
    # The module-level DATA is the Tier-2 panel, which is what the release
    # manuscript reports.
    worst = float(mp.DATA["p2_validation"]["rel_error"].abs().max())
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


def test_nunique_token_falls_back_to_na(monkeypatch):
    df = pd.DataFrame({"symbol": ["A", "B"]})
    monkeypatch.setitem(mp.DATA, "t1_series", df)
    assert mp.resolve("nunique:t1_series:market") == "n/a"
    assert mp.resolve("nunique:no_such_table:market") == "n/a"


def test_build_fails_when_panel_sizes_disagree(monkeypatch):
    monkeypatch.setitem(mp.DATA, "t1_series", mp.DATA["t1_series"].iloc[:10])
    with pytest.raises(ValueError, match=r"54 kept series but t1_series has 10 rows"):
        mp.check_panel_consistency()


def test_audit_tables_are_resolvable():
    tier2 = ROOT / "results" / "tier2" / "tables"
    cleaning = pd.read_csv(tier2 / "t0_cleaning.csv")
    assert mp.resolve("count:t0_cleaning:kept:True") == str(int(cleaning["kept"].sum()))
    fetch = pd.read_csv(tier2 / "t0_fetch.csv")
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


def test_tables_break_across_pages_with_repeating_header():
    source = mp.typst_table(["a", "b"], [["1", "2"]])
    assert "breakable: true" in source
    assert "table.header" in source
    assert "columns: 2" in source


def test_pdf_builds_from_tier2(tmp_path):
    """The release PDF is a Tier-2 artifact and must be built as one.

    This drives the real entry point in a subprocess so the environment
    override is exercised end to end: a build that silently fell back to the
    one-row Tier-1 tree would fail the panel-size and P2 assertions below.
    """
    out = tmp_path / "main.pdf"
    env = {**os.environ, "CT_OUT": "results/tier2", "CT_PAPER_OUT": str(out)}
    subprocess.run([sys.executable, "scripts/make_paper.py"], check=True,
                   cwd=ROOT, env=env, timeout=600)
    assert out.stat().st_size > 40_000
    reader = PdfReader(str(out))
    assert sum(len(page.images) for page in reader.pages) >= 4
    text = " ".join(" ".join((page.extract_text() or "").split())
                    for page in reader.pages)
    assert "{{" not in text

    # The manuscript must describe the Tier-2 panel: 54 series, not the single
    # Tier-1 row, and the P2 sentence must match the CSV status at THRESHOLD.
    t1 = pd.read_csv(ROOT / "results" / "tier2" / "tables" / "t1_series.csv")
    assert f"{len(t1)} series" in text
    p2 = pd.read_csv(ROOT / "results" / "tier2" / "tables" / "p2_validation.csv")
    worst = float(p2["rel_error"].abs().max())
    triggered = worst >= mp.THRESHOLD
    assert ("a heuristic" in text) == triggered
    # Page footers interleave into the extracted stream, so bind the status
    # sentence up to the value and check the value separately.
    sentence = ("P2 is a heuristic (stop condition triggered at" if triggered
                else "P2 is validated (max relative error")
    assert sentence in text
    assert mp.fmt(worst) in text
