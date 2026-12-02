import pytest
from ct.paths import default_out

def test_tier1_is_results():
    assert default_out(1).parts[-1] == "results"

def test_tier2_is_results_tier2():
    assert default_out(2).parts[-2:] == ("results", "tier2")

def test_bad_tier_raises():
    with pytest.raises(ValueError):
        default_out(3)

def test_make_paper_has_one_p2_source():
    from pathlib import Path
    root = Path(__file__).resolve().parents[1]
    src = (root / "scripts" / "make_paper.py").read_text(encoding="utf-8")
    assert "p2_validation_tier2" not in src
