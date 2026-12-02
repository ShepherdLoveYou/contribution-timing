import json

from scripts.verify_panel import build_report

UNIVERSE = {"GSPC.INDX": ("US", "index"), "N225.INDX": ("JP", "index")}


def test_report_marks_ok_missing_invalid(tmp_path):
    (tmp_path / "GSPC.json").write_text(json.dumps({
        "symbol": "GSPC", "market": "US", "kind": "index",
        "dates": ["2020-01-31", "2020-02-29", "2020-03-31"],
        "close": [100.0, 101.0, 102.0]}), encoding="utf-8")
    (tmp_path / "N225.json").write_text("{not json", encoding="utf-8")
    df = build_report(tmp_path, UNIVERSE)
    assert set(df["symbol"]) == {"GSPC.INDX", "N225.INDX"}
    g = df.set_index("symbol")
    assert g.loc["GSPC.INDX", "status"] == "ok"
    assert g.loc["GSPC.INDX", "rows"] == 3
    assert g.loc["N225.INDX", "status"] == "invalid"


def test_report_marks_missing_file(tmp_path):
    df = build_report(tmp_path, UNIVERSE)
    assert (df["status"] == "missing").all()
