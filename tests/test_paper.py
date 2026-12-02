"""The manuscript must build deterministically and report the P2 stop condition."""

from __future__ import annotations

import importlib.util
import os
import re
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SPEC = importlib.util.spec_from_file_location("make_paper", ROOT / "scripts" / "make_paper.py")
mp = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(mp)


def test_every_token_resolves():
    text = (ROOT / "paper" / "main.md").read_text(encoding="utf-8")
    tokens = sorted(t for t in set(re.findall(r"\{\{([^}]+)\}\}", text))
                    if not t.startswith("TABLE:"))
    assert tokens, "manuscript has no generated tokens"
    for token in tokens:
        assert "{{" not in mp.resolve(token), f"unresolved token: {token}"


def test_p2_demoted_to_heuristic():
    assert "heuristic" in mp.P2_PARA
    assert "heuristic" in mp.P2_LIMIT
    assert "heuristic" in mp.P2_STATUS
    assert "3.4576" in mp.P2_PARA and "6.6147" in mp.P2_PARA


def test_pdf_is_deterministic(tmp_path, monkeypatch):
    out = tmp_path / "main.pdf"
    monkeypatch.setattr(mp, "OUT", out)
    mp.build()
    first = out.read_bytes()
    assert len(first) > 10000
    mp.build()
    assert out.read_bytes() == first
