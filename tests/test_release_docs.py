"""The release package must carry the SSRN fields and the public correction.

The v0.1.0 documentation attributed the size of the cross-section to an EODHD
rate limit. That was a misattribution of a model-API 429, and no release
document may repeat it.
"""

from __future__ import annotations

import importlib.util
import re
from pathlib import Path

import pandas as pd

ROOT = Path(__file__).resolve().parents[1]


def test_submission_has_required_fields():
    t = (ROOT / "docs" / "submission.md").read_text(encoding="utf-8")
    for field in ("Title", "Abstract", "JEL", "G11", "Keywords", "Data availability"):
        assert field in t, field


def test_submission_leaves_the_email_for_the_author():
    # The uploader fills the address; a placeholder or a stale address in the
    # committed file would be sent to SSRN unnoticed.
    lines = (ROOT / "docs" / "submission.md").read_text(encoding="utf-8").splitlines()
    field = [l.strip() for l in lines if l.strip().startswith("Correspondence email:")]
    assert len(field) == 1, field
    assert field[0] == "Correspondence email:", field[0]


def test_citation_version_matches_the_release():
    t = (ROOT / "CITATION.cff").read_text(encoding="utf-8")
    assert re.search(r"^version:\s*0\.2\.0\s*$", t, re.MULTILINE)
    assert re.search(r"^date-released:\s*2026-12-02\s*$", t, re.MULTILINE)


def test_changelog_records_the_correction():
    t = (ROOT / "CHANGELOG.md").read_text(encoding="utf-8")
    assert "v0.2.0" in t and "EODHD" in t
    assert "429" in t or "misattribut" in t


def test_docs_drop_the_false_claim():
    for p in ("README.md", "data/README.md", "docs/replication.md"):
        assert "before the API rate limit reset" not in (ROOT / p).read_text(encoding="utf-8")


def test_make_paper_assets_has_one_p2_source():
    src = (ROOT / "scripts" / "make_paper_assets.py").read_text(encoding="utf-8")
    assert "p2_validation_tier2" not in src
    assert 'os.environ.get("CT_OUT", "results/tier2")' in src


def test_make_paper_assets_skips_absent_tables(tmp_path, monkeypatch):
    """A tree with no P2 table must skip that fragment, not crash the build."""
    spec = importlib.util.spec_from_file_location(
        "make_paper_assets", ROOT / "scripts" / "make_paper_assets.py"
    )
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)

    tables = tmp_path / "tables"
    tables.mkdir()
    pd.DataFrame({"symbol": ["AAA"], "market": ["US"]}).to_csv(
        tables / "t1_series.csv", index=False
    )
    out = tmp_path / "out"
    monkeypatch.setattr(mod, "TABLES", tables)
    monkeypatch.setattr(mod, "OUT", out)

    assert mod.main() == 0
    assert (out / "t1_series.tex").is_file()
    assert not (out / "p2_validation.tex").exists()
