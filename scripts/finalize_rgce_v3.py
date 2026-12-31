#!/usr/bin/env python3
"""Finalize RGCE-v3 AIOps2025: verify, frozen scorer, Retrieval@K, paired tests.

Only aggregates are written into the public repo; ground-truth-bearing files stay private.
"""
from __future__ import annotations

import argparse
import json
import subprocess
import sys
from collections import Counter
from pathlib import Path

import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
PIN = "3d17c836f9e04cbc5698faed6b9c1fa93f940a25bbcfb4519c8a2ab8219f3ddd"
PY = sys.executable


def run(cmd: list[str]) -> None:
    print("+", " ".join(cmd), flush=True)
    subprocess.run(cmd, cwd=str(ROOT), check=True)


def mcnemar(b: int, c: int) -> float:
    from math import comb
    n = b + c
    if n == 0:
        return 1.0
    return min(1.0, 2 * sum(comb(n, i) for i in range(min(b, c) + 1)) / (2 ** n))


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--zips", required=True)
    ap.add_argument("--gt", required=True)
    ap.add_argument("--private-dir", required=True)
    ap.add_argument("--v2-private-per-case", default="C:/Users/achsoe/Pluxa/workspace/gama-v2-private/evidence_v2_per_case.csv")
    ap.add_argument("--pin", default=PIN)
    args = ap.parse_args()

    priv = Path(args.private_dir)
    priv.mkdir(parents=True, exist_ok=True)
    gt_ids = [str(json.loads(l)["uuid"]) for l in open(args.gt, encoding="utf-8") if l.strip()]
    ids_path = priv / "rgce_v3_gt_ids.json"
    ids_path.write_text(json.dumps(gt_ids), encoding="utf-8")
    merged = priv / "rgce_v3_aiops_merged.jsonl"
    ver_out = ROOT / "results/aiops2025/rgce_v3_aiops_verification.json"
    summary_out = ROOT / "results/aiops2025/rgce_v3_aiops_summary.json"

    run([PY, "scripts/verify_rgce_v3_artifacts.py", "--zips", args.zips, "--gt-ids", str(ids_path),
         "--private-out", str(merged), "--out", str(ver_out), "--prefix", "RGCEV3_AIOPS",
         "--code", "rgce-v3-aiops2025", "--pin", args.pin, "--total-shards", "20"])

    sys.path.insert(0, str(ROOT))
    from scripts.aiops2025_score import targets
    gt = {str(json.loads(l)["uuid"]): json.loads(l) for l in open(args.gt, encoding="utf-8") if l.strip()}
    rows = [json.loads(l) for l in open(merged, encoding="utf-8") if l.strip()]
    assert len(rows) == 400
    preds = priv / "rgce_v3_aiops_predictions.jsonl"
    preds.write_text("".join(json.dumps({
        "uuid": r["case_id"], "case_id": r["case_id"], "component": r["component"],
        "reason": r["reason"], "reasoning_trace": r["reasoning_trace"],
    }, ensure_ascii=False) + "\n" for r in rows), encoding="utf-8")
    run([PY, "scripts/aiops2025_score.py", "--pred", f"rgce_v3={preds}", "--gt", args.gt,
         "--out", str(priv / "rgce_v3_score")])
    score = json.loads((priv / "rgce_v3_score/scores.json").read_text(encoding="utf-8"))["rgce_v3"]

    fam = lambda x: x.rsplit("-", 1)[0] if x.rsplit("-", 1)[-1].isdigit() else x
    metrics = {}
    for k in (1, 3, 5, 10, 20, 50, 100):
        metrics[f"exact@{k}"] = sum(bool(set(targets(gt[r["case_id"]])) & {x["entity"] for x in r["ranking"][:k]}) for r in rows)
        metrics[f"family@{k}"] = sum(bool({fam(x) for x in targets(gt[r["case_id"]])} & {fam(x["entity"]) for x in r["ranking"][:k]}) for r in rows)
    metrics["top1_exact"] = sum(r["component"] in set(targets(gt[r["case_id"]])) for r in rows)
    metrics["target_present"] = sum(bool(set(targets(gt[r["case_id"]])) & set(r["inventory"])) for r in rows)
    metrics["arms"] = dict(Counter(r["arm"] for r in rows))
    metrics["mean_trace_steps"] = round(sum(len(r["reasoning_trace"]) for r in rows) / len(rows), 2)

    per_case = priv / "rgce_v3_aiops_per_case.csv"
    v2 = pd.read_csv(args.v2_private_per_case).set_index("case_id")
    cur = pd.DataFrame([{"case_id": r["case_id"], "hit@5": bool(set(targets(gt[r["case_id"]])) & {x["entity"] for x in r["ranking"][:5]}),
                         "hit@20": bool(set(targets(gt[r["case_id"]])) & {x["entity"] for x in r["ranking"][:20]}),
                         "arm": r["arm"], "category": gt[r["case_id"]].get("fault_category")} for r in rows]).set_index("case_id")
    assert list(cur.index) == list(v2.index)
    paired = {}
    for k in ("hit@5", "hit@20"):
        a, b = cur[k].astype(bool), v2[k].astype(bool)
        paired[k] = {"v2": int(b.sum()), "v3": int(a.sum()),
                     "v3_only": int((a & ~b).sum()), "v2_only": int((~a & b).sum()),
                     "p_mcnemar": round(mcnemar(int((a & ~b).sum()), int((~a & b).sum())), 6)}
    by_cat = {}
    for r in rows:
        c = str(gt[r["case_id"]].get("fault_category"))
        d = by_cat.setdefault(c, {"n": 0, "top1": 0, "exact@20": 0, "tdp": 0})
        t = set(targets(gt[r["case_id"]]))
        d["n"] += 1
        d["top1"] += int(r["component"] in t)
        d["exact@20"] += int(bool(t & {x["entity"] for x in r["ranking"][:20]}))
        d["tdp"] += int(r["arm"] == "tdp")
    summary = {"n": 400, "frozen_scorer": {k: score[k] for k in ("LA", "TA", "Exp", "Eff", "APL", "Final", "Final_ci95")},
               "retrieval": metrics, "paired_vs_v2": paired, "by_category": by_cat}
    summary_out.write_text(json.dumps(summary, indent=1) + "\n", encoding="utf-8")
    print(json.dumps({"frozen_scorer": summary["frozen_scorer"], "retrieval": metrics, "paired_vs_v2": paired}, indent=1))


if __name__ == "__main__":
    main()
