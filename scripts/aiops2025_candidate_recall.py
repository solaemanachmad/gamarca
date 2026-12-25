#!/usr/bin/env python3
"""V9.0 diagnostic: candidate recall from verified AIOps2025 shard CSVs.

Reads private ground truth only for aggregate diagnostics. Writes no per-case ground truth.
Also enforces prediction identity against the frozen V8 submission JSONL before analysis.
"""
from __future__ import annotations

import argparse
import glob
import json
import os
from collections import defaultdict

import pandas as pd

from scripts.aiops2025_score import read_jsonl, targets


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--csv", required=True, help="glob for extracted V9CAND_s*.csv files")
    ap.add_argument("--predictions", required=True, help="glob for V9CAND_s*.jsonl submission files")
    ap.add_argument("--v8-predictions", required=True)
    ap.add_argument("--gt", required=True)
    ap.add_argument("--out", required=True)
    a = ap.parse_args()

    files = sorted(glob.glob(a.csv))
    pred_files = sorted(glob.glob(a.predictions))
    assert len(files) == 20, len(files)
    assert len(pred_files) == 20, len(pred_files)
    df = pd.concat([pd.read_csv(p) for p in files], ignore_index=True)
    assert len(df) == 400 and df["case_id"].nunique() == 400
    assert "error" not in df.columns or df["error"].isna().all()

    def predictions(paths):
        out = {}
        for path in paths:
            for row in read_jsonl(path):
                assert row["uuid"] not in out, row["uuid"]
                out[row["uuid"]] = row
        return out

    pred = predictions(pred_files)
    v8 = predictions([a.v8_predictions])
    assert set(pred) == set(v8) == set(df["case_id"].astype(str))
    fields = ("component", "reason", "time", "reasoning_trace")
    mismatches = [u for u in pred if any(pred[u].get(k) != v8[u].get(k) for k in fields)]
    assert not mismatches, f"V9 prediction identity failed for {len(mismatches)} cases: {mismatches[:5]}"

    gt_rows = read_jsonl(a.gt)
    gt = {str(row["uuid"]): row for row in gt_rows}
    assert len(gt) == 400 and set(gt) == set(pred)

    records = []
    for row in df.to_dict("records"):
        case_id = str(row["case_id"])
        rank = json.loads(row["entity_rank_json"])
        distances = json.loads(row["topology_distance_json"])
        assert 1 <= len(rank) <= 5
        assert set(distances) == {x["entity"] for x in rank}
        entities = [x["entity"] for x in rank]
        assert len(entities) == len(set(entities))
        wanted = set(targets(gt[case_id]))
        hits = [bool(wanted & set(entities[:k])) for k in (1, 3, 5)]
        top1_correct = bool(wanted & {entities[0]})
        records.append({
            "case_id": case_id,
            "fault_category": gt[case_id].get("fault_category", "unknown"),
            "instance_type": gt[case_id].get("instance_type", "unknown"),
            "top1": int(hits[0]), "top3": int(hits[1]), "top5": int(hits[2]),
            "top1_error": int(not top1_correct),
            "rescued_2_5": int(not top1_correct and hits[2]),
            "rescued_2_3": int(not top1_correct and hits[1]),
            "candidate_mass": float(sum(float(x.get("p", 0)) for x in rank)),
            "correct_distance": min((distances[e] for e in wanted if e in distances and distances[e] is not None), default=None),
        })

    def summarize(rows):
        n = len(rows)
        return {
            "n": n,
            "top1": sum(r["top1"] for r in rows) / n,
            "top3": sum(r["top3"] for r in rows) / n,
            "top5": sum(r["top5"] for r in rows) / n,
            "top1_errors": sum(r["top1_error"] for r in rows),
            "rescued_2_3": sum(r["rescued_2_3"] for r in rows),
            "rescued_2_5": sum(r["rescued_2_5"] for r in rows),
            "rescued_share_of_top1_errors": (sum(r["rescued_2_5"] for r in rows) / sum(r["top1_error"] for r in rows)
                                                if sum(r["top1_error"] for r in rows) else None),
            "mean_candidate_mass": sum(r["candidate_mass"] for r in rows) / n,
        }

    by_category, by_level, by_distance = {}, {}, defaultdict(list)
    distance_bins = defaultdict(list)
    for row in records:
        by_category.setdefault(row["fault_category"], []).append(row)
        by_level.setdefault(row["instance_type"], []).append(row)
        distance = row["correct_distance"]
        key = "no_path" if distance is None else ("0" if distance == 0 else "1" if distance == 1 else "2" if distance == 2 else "3+")
        distance_bins[key].append(row)
    distance_summary = {k: summarize(v) for k, v in sorted(distance_bins.items())}

    result = {
        "status": "VERIFIED_DIAGNOSTIC",
        "n_cases": len(records),
        "prediction_identity": {"cases": len(pred), "fields": fields, "mismatches": 0},
        "overall": summarize(records),
        "by_fault_category": {k: summarize(v) for k, v in sorted(by_category.items())},
        "by_instance_type": {k: summarize(v) for k, v in sorted(by_level.items())},
        "by_correct_entity_topology_distance": distance_summary,
        "notes": [
            "Candidate matching uses the frozen scorer's exact target-name semantics.",
            "entity_rank contains at most five marginal entity candidates; top-k recall is therefore capped at five.",
            "Topology distance is descriptive and was not used in inference.",
            "No threshold or model parameter was fitted in this diagnostic.",
        ],
    }
    os.makedirs(os.path.dirname(os.path.abspath(a.out)), exist_ok=True)
    with open(a.out, "w", encoding="utf-8") as f:
        json.dump(result, f, indent=1)
    print(json.dumps(result, indent=1))


if __name__ == "__main__":
    main()
