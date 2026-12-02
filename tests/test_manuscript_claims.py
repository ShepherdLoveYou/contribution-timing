"""The manuscript must describe the measured Tier-2 panel, not an imagined one."""

from __future__ import annotations

import re
from pathlib import Path

MD = Path("paper/main.md").read_text(encoding="utf-8")


def test_false_rate_limit_sentence_gone():
    assert "before the API rate limit reset" not in MD
    assert "Neither series is present" not in MD


def test_kospi_and_nikkei_are_estimated_or_explained():
    assert "KOSPI" in MD and "Nikkei" in MD
    assert "pre-registered counterexample" not in MD


def test_every_reference_has_a_year():
    block = MD.split("## References", 1)[1].split("## Appendix A", 1)[0]
    entries = [l for l in block.splitlines() if l.strip()]
    assert len(entries) >= 9
    assert all(re.search(r"\b(19|20)\d{2}\b", l) for l in entries)


def test_abstract_reports_measured_count():
    abstract = MD.split("## Abstract", 1)[1].split("## 1. Introduction", 1)[0]
    assert "{{csvstat:t1_series:nrows}}" in abstract
