import json
import os
import subprocess
import sys


def _run(tmp_path):
    env = {**os.environ, "CT_TIER": "1", "CT_OUT": str(tmp_path)}
    subprocess.run([sys.executable, "scripts/run_all.py"], check=True, env=env, timeout=600)


def test_run_all_produces_manifest(tmp_path):
    _run(tmp_path)
    assert os.path.exists(tmp_path / "tables" / "t1_series.csv")
    assert os.path.exists(tmp_path / "run_manifest.json")
    m = json.load(open(tmp_path / "run_manifest.json"))
    assert {"seed", "tier", "versions"} <= set(m)


def test_committed_results_match(tmp_path):
    _run(tmp_path)
    a = open(tmp_path / "tables" / "t1_series.csv").read()
    b = open("results/tables/t1_series.csv").read()
    assert a == b


def test_all_required_artifacts_exist(tmp_path):
    _run(tmp_path)
    tables = ["t1_series", "t2_factors", "t2b_dividend", "t3_families",
              "t4_funding", "t5_windows", "t6_placebo", "t7_predictor",
              "p2_validation", "s1", "s2", "s3", "s4", "s5", "s1_drift"]
    for name in tables:
        assert os.path.exists(tmp_path / "tables" / f"{name}.csv"), name
    for name in ("f1", "f2", "f3", "f4"):
        assert os.path.getsize(tmp_path / "figures" / f"{name}.pdf") > 1000
        assert os.path.getsize(tmp_path / "figures" / f"{name}.png") > 1000
