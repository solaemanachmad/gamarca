#!/usr/bin/env python3
"""Evaluation-only: score RGCE-v3 RCA100 predictions with the frozen scorer.

Reads answer_key/ strictly for evaluation; writes ONLY aggregate scores (no
ground-truth-bearing per-case rows) to the public output path.
"""
from __future__ import annotations

import argparse
import json
import os
import sys
from collections import Counter
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--data", required=True)
    ap.add_argument("--pred", required=True)
    ap.add_argument("--out", required=True)
    args = ap.parse_args()

    import config
    from data.rca100.loader import Case, list_case_ids
    from evaluation.scoring import full_case_report, load_ground_truth
    from schema import RCAResult

    config.DATASET_ROOT = args.data
    config.CASES_DIR = os.path.join(args.data, "cases")
    config.ANSWER_KEY_DIR = os.path.join(args.data, "answer_key")
    config.MANIFEST_PATH = os.path.join(args.data, "manifest.txt")

    ids = list_case_ids()
    preds = {str(json.loads(l)["case_id"]): json.loads(l) for l in open(args.pred, encoding="utf-8") if l.strip()}
    assert set(preds) == set(ids), (len(preds), len(ids))

    rows, retrieval = [], {}
    for cid in ids:
        p = preds[cid]
        case = Case(cid, cases_dir=config.CASES_DIR)
        gt = load_ground_truth(cid, name_index=case.name_index, answer_key_dir=config.ANSWER_KEY_DIR)
        result = RCAResult(
            case_id=cid,
            predicted_entity_ids=[p["component"]] + [x["entity"] for x in p["ranking"][:5]],
            predicted_fault_type="",
            reasoning_chain=[s["observation"] for s in p["reasoning_trace"]],
            confidence=1.0,
        )
        rep = full_case_report(result, gt, case.topology)
        rows.append(rep)
        t = set(gt.target_entity_ids)
        fam = lambda x: x.rsplit("-", 1)[0] if x.rsplit("-", 1)[-1].isdigit() else x
        rank = [x["entity"] for x in p["ranking"]]
        for k in (1, 3, 5, 10, 20, 50, 100):
            retrieval[f"exact@{k}"] = retrieval.get(f"exact@{k}", 0) + int(bool(t & set(rank[:k])))
            retrieval[f"family@{k}"] = retrieval.get(f"family@{k}", 0) + int(bool({fam(x) for x in t} & {fam(x) for x in rank[:k]}))
        retrieval["target_present"] = retrieval.get("target_present", 0) + int(bool(t & set(p["inventory"])))

    keys = ("entity_localization", "fault_identification", "reasoning_process", "final_score",
            "rcl_strict", "rcl_exact", "reasoning_process_nodes", "final_score_nodes")
    agg = {k: round(float(np.mean([r[k] for r in rows])), 4) for k in keys}
    agg["n"] = len(rows)
    agg["arms"] = dict(Counter(preds[c]["arm"] for c in ids))
    agg["retrieval"] = retrieval
    Path(args.out).write_text(json.dumps(agg, indent=1) + "\n", encoding="utf-8")
    print(json.dumps(agg, indent=1))


if __name__ == "__main__":
    main()
