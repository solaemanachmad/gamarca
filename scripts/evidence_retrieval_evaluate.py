#!/usr/bin/env python3
"""Evaluate frozen EVIDENCE-RCA retrieval. Ground-truth output stays private."""
from __future__ import annotations
import argparse, json, sys
from collections import defaultdict
from pathlib import Path
import pandas as pd
ROOT = Path(__file__).resolve().parents[1]; sys.path.insert(0, str(ROOT))
from scripts.aiops2025_score import targets


def main():
    ap = argparse.ArgumentParser(); ap.add_argument("--inputs", nargs="+", required=True); ap.add_argument("--gt", required=True)
    ap.add_argument("--out", required=True); ap.add_argument("--private-out", required=True); args = ap.parse_args()
    gt = {str(json.loads(l)["uuid"]): json.loads(l) for l in open(args.gt, encoding="utf-8") if l.strip()}
    rows, seen = [], set()
    for p in sorted(args.inputs):
        for line in open(p, encoding="utf-8"):
            if not line.strip(): continue
            r = json.loads(line); u = r["case_id"]; assert u not in seen; seen.add(u); assert u in gt
            target = set(targets(gt[u])); family = {x.rsplit("-", 1)[0] if x.rsplit("-", 1)[-1].isdigit() else x for x in target}
            rank = [x["entity"] for x in r["ranking"]]; inventory = set(r["inventory"])
            row = {"case_id": u, "fault_category": gt[u].get("fault_category"), "instance_type": gt[u].get("instance_type"),
                   "target_present": bool(target & inventory), "n_inventory": len(inventory)}
            for k in (1, 3, 5, 10, 20, 50, 100):
                row[f"hit@{k}"] = bool(target & set(rank[:k])); row[f"family_hit@{k}"] = bool(family & {x.rsplit("-", 1)[0] if x.rsplit("-", 1)[-1].isdigit() else x for x in rank[:k]})
            for channel, values in r["channels"].items():
                cr = [x["entity"] for x in values]
                for k in (1, 5, 20, 100): row[f"{channel}_hit@{k}"] = bool(target & set(cr[:k]))
            rows.append(row)
    assert len(rows) == len(gt) == 400, (len(rows), len(gt))
    df = pd.DataFrame(rows); private = Path(args.private_out); private.parent.mkdir(parents=True, exist_ok=True)
    if private.exists(): raise SystemExit(f"private output exists: {private}")
    df.to_csv(private, index=False)
    metrics = [c for c in df.columns if "_hit@" in c]
    summary = {"n": len(df), "target_present": int(df.target_present.sum()), "metrics": {c: int(df[c].sum()) for c in metrics},
               "by_category": {str(k): {c: int(g[c].sum()) for c in metrics} | {"n": len(g)} for k, g in df.groupby("fault_category")},
               "by_level": {str(k): {c: int(g[c].sum()) for c in metrics} | {"n": len(g)} for k, g in df.groupby("instance_type")}}
    out = Path(args.out); out.parent.mkdir(parents=True, exist_ok=True); out.write_text(json.dumps(summary, indent=1) + "\n")
    print(json.dumps({k: v for k, v in summary.items() if k not in ("by_category", "by_level")}, indent=1))


if __name__ == "__main__": main()
