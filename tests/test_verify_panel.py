import json

from scripts.verify_panel import build_report, main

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


def test_invalid_file_reports_its_real_size(tmp_path):
    payload = "{not json"
    (tmp_path / "N225.json").write_text(payload, encoding="utf-8")
    df = build_report(tmp_path, {"N225.INDX": ("JP", "index")})
    assert df.loc[0, "status"] == "invalid"
    assert df.loc[0, "bytes"] == len(payload.encode("utf-8"))


def test_missing_file_keeps_zero_bytes(tmp_path):
    df = build_report(tmp_path, {"N225.INDX": ("JP", "index")})
    assert df.loc[0, "status"] == "missing"
    assert df.loc[0, "bytes"] == 0


def test_main_fails_when_nothing_verified(tmp_path):
    out = tmp_path / "t0_fetch.csv"
    assert main(["--dir", str(tmp_path), "--out", str(out)]) != 0
    assert out.exists()


def test_main_succeeds_when_one_file_verifies(tmp_path):
    (tmp_path / "GSPC.json").write_text(json.dumps({
        "symbol": "GSPC", "market": "US", "kind": "index",
        "dates": ["2020-01-31"], "close": [100.0]}), encoding="utf-8")
    out = tmp_path / "t0_fetch.csv"
    assert main(["--dir", str(tmp_path), "--out", str(out)]) == 0
