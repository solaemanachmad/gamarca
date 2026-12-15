#!/usr/bin/env python3
"""Score the five Core v2 variants with the FROZEN AIOps2025 scorer.

This script never implements a metric of its own: it imports
``scripts/aiops2025_score.py`` unchanged and calls its ``score``/``aggregate``
functions. Ground truth is used only inside that scorer. Per-case tables stay in
a PRIVATE directory; only aggregate tables and descriptive comparisons are
written under results/aiops2025/core_v2/ for publication.

    python scripts/evaluate_core_v2.py \
      --gt DIR/gama-v2-private/groundtruth.jsonl \
      --preds DIR/gama-v2-private/predictions \
      --private DIR/gama-v2-private \
      --out results/aiops2025/core_v2
"""
from __future__ import annotations

import argparse
import importlib.util
import json
import os
from pathlib import Path

import numpy as np
import pandas as pd
from scipy.stats import wilcoxon

VARIANTS = ["adapter_hierarchy", "joint", "fusion", "temporal", "integrated"]
B, SEED = 5000, 0


def load_frozen_scorer(path: str):
    spec = importlib.util.spec_from_file_location("frozen_aiops2025_score", path)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def read_jsonl(path: str) -> list:
    with open(path, encoding="utf-8") as fh:
        return [json.loads(line) for line in fh if line.strip()]


def paired_ci(diff: np.ndarray) -> tuple:
    rng = np.random.default_rng(SEED)
    means = diff[rng.integers(0, len(diff), (B, len(diff)))].mean(axis=1)
    return float(np.percentile(means, 2.5)), float(np.percentile(means, 97.5))


def transitions(base: pd.DataFrame, other: pd.DataFrame, col: str) -> dict:
    m = base[["case_id", col]].merge(other[["case_id", col]], on="case_id", suffixes=("_v1", "_v2"))
    b, v = m[f"{col}_v1"].to_numpy(float), m[f"{col}_v2"].to_numpy(float)
    return {"both_hit": int(((b == 1) & (v == 1)).sum()), "gained": int(((b == 0) & (v == 1)).sum()),
            "lost": int(((b == 1) & (v == 0)).sum()), "both_miss": int(((b == 0) & (v == 0)).sum()),
            "net": int(((b == 0) & (v == 1)).sum() - ((b == 1) & (v == 0)).sum())}


def clean_summary(s: dict) -> dict:
    """Keep only JSON-safe, label-free aggregate fields."""
    keys = ("n", "LA", "TA", "Exp", "Exp_pooled", "Eff", "APL", "Final", "Final_ci95", "joint_LA_and_TA",
            "n_missing", "partial")
    return {k: s[k] for k in keys if k in s}


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--gt", required=True)
    ap.add_argument("--preds", required=True)
    ap.add_argument("--private", required=True)
    ap.add_argument("--out", required=True)
    ap.add_argument("--scorer", default="scripts/aiops2025_score.py")
    a = ap.parse_args()

    scorer = load_frozen_scorer(a.scorer)
    gts = read_jsonl(a.gt)
    arms = {"v1_baseline": os.path.join(a.preds, "v1_baseline.jsonl")}
    arms.update({v: os.path.join(a.preds, f"{v}.jsonl") for v in VARIANTS})

    os.makedirs(os.path.join(a.private, "scored"), exist_ok=True)
    os.makedirs(a.out, exist_ok=True)
    tables, summaries = {}, {}
    for name, path in arms.items():
        tbl, summ = scorer.score(read_jsonl(path), gts)
        assert summ["n"] == 400 and summ["n_missing"] == 0 and not summ["partial"], (name, "incomplete run")
        tbl["joint_la_ta"] = ((tbl["la"] == 1) & (tbl["ta"] == 1)).astype(int)
        summ["joint_LA_and_TA"] = float(tbl["joint_la_ta"].mean())
        tables[name], summaries[name] = tbl, summ
        tbl.to_csv(os.path.join(a.private, "scored", f"{name}_scored.csv"), index=False)

    base = tables["v1_baseline"]
    assert abs(summaries["v1_baseline"]["Final"] - 24.76999340936841) < 1e-7, "baseline reproduction failed"

    paired = {}
    for v in VARIANTS:
        t = tables[v]
        diff = (t["final_case"].to_numpy(float) - base["final_case"].to_numpy(float))
        p = wilcoxon(diff).pvalue if np.any(diff != 0) else 1.0
        paired[v] = {
            "mean_final_delta": float(diff.mean()),
            "delta_ci95": paired_ci(diff),
            "wilcoxon_p_two_sided": float(p),
            "n_better": int((diff > 0).sum()), "n_worse": int((diff < 0).sum()),
            "n_equal": int((diff == 0).sum()),
            "la_transitions": transitions(base, t, "la"),
            "ta_transitions": transitions(base, t, "ta"),
            "joint_transitions": transitions(base, t, "joint_la_ta"),
        }

    by_category, by_level = {}, {}
    for name in arms:
        s = summaries[name]
        by_category[name] = {k: clean_summary(x) for k, x in s["by_category"].items()}
        by_level[name] = {k: clean_summary(x) for k, x in s["by_level"].items()}

    result = {
        "protocol": "Frozen scripts/aiops2025_score.py (Cai et al. eq. 1-4), seed 0, 5000 case-bootstrap resamples",
        "status": "post-hoc exploratory on AIOps2025; not an independent zero-shot or held-out confirmation",
        "arms": {k: clean_summary(v) for k, v in summaries.items()},
        "paired_vs_v1": paired,
        "by_fault_category": by_category,
        "by_entity_level": by_level,
        "private_scored_tables": "kept outside repository",
    }
    with open(os.path.join(a.out, "scores.json"), "w", encoding="utf-8") as fh:
        json.dump(result, fh, indent=1, ensure_ascii=False)

    cols = ["LA", "TA", "Exp", "Exp_pooled", "Eff", "APL", "Final", "joint_LA_and_TA"]
    rows = []
    for name in arms:
        row = {"arm": name, "n": summaries[name]["n"]}
        row.update({c: summaries[name][c] for c in cols})
        row["Final_lo"], row["Final_hi"] = summaries[name]["Final_ci95"]
        rows.append(row)
    pd.DataFrame(rows).to_csv(os.path.join(a.out, "metrics.csv"), index=False)
    print("baseline Final reproduced:", summaries["v1_baseline"]["Final"])
    for v in VARIANTS:
        s, p = summaries[v], paired[v]
        print(f"{v:<20} Final {s['Final']:.2f} [{s['Final_ci95'][0]:.2f}, {s['Final_ci95'][1]:.2f}] "
              f"delta {p['mean_final_delta']:+.2f} p={p['wilcoxon_p_two_sided']:.3g} "
              f"LA gain/loss {p['la_transitions']['gained']}/{p['la_transitions']['lost']}")
    print("written:", os.path.join(a.out, "scores.json"), "and metrics.csv")


if __name__ == "__main__":
    main()
