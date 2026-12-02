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
    worst = float(pd.read_csv(ROOT / "results" / "tables" / "p2_validation.csv")["rel_error"].abs().max())
    triggered = worst >= 0.20
    assert ("heuristic" in mp.P2_PARA) == triggered
    assert ("heuristic" in mp.P2_LIMIT) == triggered
    assert ("heuristic" in mp.P2_STATUS) == triggered
    assert mp.fmt(worst) in mp.P2_STATUS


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
