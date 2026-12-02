from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]

def default_out(tier: int) -> Path:
    if tier == 1:
        return ROOT / "results"
    if tier == 2:
        return ROOT / "results" / "tier2"
    raise ValueError(f"tier must be 1 or 2, got {tier}")
