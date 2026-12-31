#!/usr/bin/env python3
"""One-command finalization of EVIDENCE-RCA v2 after all 20 archives are downloaded.

Runs the pinned verification, then the frozen Retrieval@K evaluator, then a paired
v2-vs-v1 McNemar comparison. Only aggregates are written into the public repo;
ground-truth-bearing per-case files remain in the private directory.
"""
from __future__ import annotations

import argparse
import json
import subprocess
import sys
from pathlib import Path

import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
PIN_CODE = "a56e58f0f89dddf893eb0f7f605eb8e860dd43dc"
PIN_PAYLOAD = "a4d4a9a1c1e130a6f44684775169efe310ff793c108279f879faf36a13aace96"
PY = sys.executable


def run(cmd: list[str]) -> None:
    print("+", " ".join(cmd), flush=True)
    subprocess.run(cmd, cwd=str(ROOT), check=True)


def mcnemar(b: int, c: int) -> float:
    """Exact two-sided binomial McNemar p-value (no continuity correction)."""
    from math import comb

    n = b + c
    if n == 0:
        return 1.0
    k = min(b, c)
    tail = sum(comb(n, i) for i in range(k + 1)) / (2 ** n)
    return min(1.0, 2 * tail)


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--zips", required=True, help="directory with EVIDENCEV2_sXXof20_all.zip + .sha256")
    ap.add_argument("--gt", required=True, help="private groundtruth.jsonl")
    ap.add_argument("--private-dir", required=True)
    ap.add_argument("--v1-private-csv", default="C:/Users/achsoe/Pluxa/workspace/gama-v2-private/evidence_per_case_v2.csv")
    args = ap.parse_args()

    priv = Path(args.private_dir)
    priv.mkdir(parents=True, exist_ok=True)
    verify_out = ROOT / "results/aiops2025/evidence_v2_verification.json"
    summary_out = ROOT / "results/aiops2025/evidence_v2_retrieval_summary.json"
    compare_out = ROOT / "results/aiops2025/evidence_v2_comparison.json"
    merged = priv / "evidence_v2_merged.jsonl"
    per_case = priv / "evidence_v2_per_case.csv"

    run([
        PY, "scripts/verify_evidence_retrieval_artifacts.py",
        "--zips", args.zips, "--gt", args.gt,
        "--private-out", str(merged), "--out", str(verify_out),
        "--prefix", "EVIDENCEV2", "--code", "evidence-rca-v2", "--pin", PIN_PAYLOAD,
    ])
    run([
        PY, "scripts/evidence_retrieval_evaluate.py",
        "--inputs", str(merged), "--gt", args.gt,
        "--out", str(summary_out), "--private-out", str(per_case),
    ])

    v2 = pd.read_csv(per_case).set_index("case_id").sort_index()
    v1 = pd.read_csv(args.v1_private_csv).set_index("case_id").sort_index()
    assert list(v2.index) == list(v1.index) and len(v2) == 400

    tests = {}
    for metric in ("hit@5", "hit@20", "family_hit@5", "family_hit@20"):
        a = v2[metric].astype(bool)
        b = v1[metric].astype(bool)
        tests[metric] = {
            "v1": int(b.sum()), "v2": int(a.sum()),
            "v2_only": int((a & ~b).sum()), "v1_only": int((~a & b).sum()),
            "p_mcnemar_exact": round(mcnemar(int((a & ~b).sum()), int((~a & b).sum())), 6),
        }

    summary = json.loads(summary_out.read_text(encoding="utf-8"))
    comparison = {
        "input_pin": PIN_CODE, "payload_pin": PIN_PAYLOAD,
        "n": 400, "target_present": summary["target_present"],
        "v2_metrics": summary["metrics"],
        "v1_metrics": {k: int(v1[k].sum()) for k in summary["metrics"] if k in v1.columns},
        "paired_tests": tests,
        "best_single_channel_v1_metric_hit@20": 304,
        "decision_rule": "v2 exact@20 > 304 -> evidence assessment; else v2 is negative ablation #2",
    }
    compare_out.write_text(json.dumps(comparison, indent=1) + "\n", encoding="utf-8")
    print(json.dumps({"v2_metrics_subset": {k: v for k, v in summary["metrics"].items() if k in ("hit@1", "hit@5", "hit@20", "hit@50", "family_hit@20")}, "paired_tests": tests}, indent=1))


if __name__ == "__main__":
    main()
