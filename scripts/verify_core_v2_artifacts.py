#!/usr/bin/env python3
"""Verify the 20 Core v2 quarter-shard ZIPs and merge answers, without scoring.

The ground-truth file is read ONLY to compare case identifiers; no label or
ground-truth value is copied into any output of this script. Extracted files,
merged answer JSONL and per-case scored tables belong in a PRIVATE directory
outside the published repository.

    python scripts/verify_core_v2_artifacts.py \
      --zips DIR/gama-v2-outputs --baseline-zips DIR/gama-v2-baseline/out \
      --gt DIR/gama-v2-private/groundtruth.jsonl \
      --private DIR/gama-v2-private \
      --out results/aiops2025/core_v2/verification.json
"""
from __future__ import annotations

import argparse
import csv
import hashlib
import json
import os
import zipfile
from collections import defaultdict

PIN = "2b47afbcabcc7df2ca0dcbdaa3523568253a84ba"
CODE_COMMIT = "43451b346aaa78c36a1564c1d1b6b3ba217e9086"
BASELINE_COMMIT = "d183d093e73ec88d30c91f34a79ab6913a63c471"
VARIANTS = {
    "adapter_hierarchy": ("AIOPS_CORE_V2_ADAPTER_HIER", "adapter_hierarchy"),
    "joint": ("AIOPS_CORE_V2_JOINT", "joint"),
    "fusion": ("AIOPS_CORE_V2_FUSION", "fusion"),
    "temporal": ("AIOPS_CORE_V2_TEMPORAL", "temporal"),
    "integrated": ("AIOPS_CORE_V2_INTEGRATED", "integrated"),
}


def sha256_bytes(b: bytes) -> str:
    return hashlib.sha256(b).hexdigest()


def sha256_file(p: str) -> str:
    h = hashlib.sha256()
    with open(p, "rb") as fh:
        for chunk in iter(lambda: fh.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def parse_sidecar(text: str) -> dict:
    out = {}
    for line in text.splitlines():
        parts = line.split()
        if len(parts) >= 2:
            out[os.path.basename(parts[1].lstrip("*"))] = parts[0].lower()
    return out


def read_jsonl_bytes(b: bytes) -> list:
    return [json.loads(line) for line in b.decode("utf-8").splitlines() if line.strip()]


def case_ids(rows: list) -> list:
    return [str(r.get("uuid") or r.get("case_id") or "") for r in rows]


def verify_archive(zp: str, sidep: str, want_shard: str, want_name: str, prefix: str,
                   private: str) -> dict:
    """Verify one ZIP against both sidecars; extract only after every check passes."""
    with open(sidep, encoding="utf-8") as fh:
        external = parse_sidecar(fh.read())
    zip_sha = sha256_file(zp)
    assert external.get(os.path.basename(zp)) == zip_sha, (zp, "external ZIP sha mismatch")

    with zipfile.ZipFile(zp) as z:
        names = z.namelist()
        inner_side = [n for n in names if n.endswith(".sha256")]
        assert len(inner_side) == 1, (zp, "expected one inner sha sidecar")
        inner = parse_sidecar(z.read(inner_side[0]).decode("utf-8"))
        payload = [n for n in names if not n.endswith(".sha256")]
        assert set(inner) == {os.path.basename(n) for n in payload}, (zp, "inner sidecar file set")
        for n in payload:
            assert inner[os.path.basename(n)] == sha256_bytes(z.read(n)), (zp, n, "inner sha mismatch")

        need = {f"{want_name}.{ext}" for ext in ("csv", "jsonl", "manifest.json", "log", "sha256", "checkpoint.json")}
        assert {os.path.basename(n) for n in payload} == need - {f"{want_name}.sha256"}, (zp, "file set")
        m = json.loads(z.read(f"{want_name}.manifest.json"))
        assert m["shard"] == want_shard, (zp, "shard", m.get("shard"), want_shard)
        assert m["fresh"] is True and m["n_errors"] == 0, (zp, "fresh/errors")
        assert m["n_cases_this_shard"] == 100 and m["expect_total_cases"] == 400, (zp, "case count")
        assert m["profile"] == "aiops2025" and m["arm"] == "gama" and m["model"] is None, (zp, "profile")
        assert m["modules"] == "mm,trace,typing,load,text,chain", (zp, "modules")
        assert m["history_mask"] == "none", (zp, "history mask")

        answers = read_jsonl_bytes(z.read(f"{want_name}.jsonl"))
        ids = case_ids(answers)
        assert len(ids) == len(set(ids)) == 100, (zp, "unique case ids", len(ids), len(set(ids)))
        rows = list(csv.DictReader(z.read(f"{want_name}.csv").decode("utf-8").splitlines()))
        assert len(rows) == 100, (zp, "csv rows")
        cp = json.loads(z.read(f"{want_name}.checkpoint.json"))
        assert cp.get("n_completed") == 100 and cp.get("fresh") is True, (zp, "checkpoint")
        if prefix:
            assert all(str(r.get("core_v2_config")) == prefix for r in rows), (zp, "config label")

        dst = os.path.join(private, "extracted", want_name)
        os.makedirs(dst, exist_ok=True)
        for n in payload:
            with open(os.path.join(dst, os.path.basename(n)), "wb") as fh:
                fh.write(z.read(n))

    return {
        "zip": os.path.basename(zp),
        "zip_sha256": zip_sha,
        "zip_bytes": os.path.getsize(zp),
        "manifest": {k: m[k] for k in ("commit", "shard", "fresh", "n_errors", "n_cases_this_shard",
                                        "expect_total_cases", "wall_s", "finished") if k in m},
        "cases": len(ids),
        "unique_cases": len(set(ids)),
        "ids": ids,
        "answers": answers,
    }


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--zips", required=True)
    ap.add_argument("--baseline-zips", required=True)
    ap.add_argument("--gt", required=True)
    ap.add_argument("--private", required=True)
    ap.add_argument("--out", required=True)
    ap.add_argument("--pin", default=PIN)
    a = ap.parse_args()

    with open(a.gt, encoding="utf-8") as fh:
        gt_ids = [str(json.loads(line).get("uuid")) for line in fh if line.strip()]
    assert len(gt_ids) == len(set(gt_ids)) == 400, ("ground truth ids", len(gt_ids))
    gt_set = set(gt_ids)

    pred_dir = os.path.join(a.private, "predictions")
    os.makedirs(pred_dir, exist_ok=True)
    report = {"pin": a.pin, "variants": {}, "baseline": {}, "checks": {}}

    for variant, (prefix, config_key) in VARIANTS.items():
        collected, shards = [], []
        for k in range(4):
            name = f"{prefix}_Q{k}"
            zp = os.path.join(a.zips, f"{name}_all.zip")
            v = verify_archive(zp, zp + ".sha256", f"{k}/4", name, config_key, a.private)
            assert v["manifest"]["commit"] == CODE_COMMIT[:7], (variant, k, v["manifest"]["commit"])
            shards.append({k2: v2 for k2, v2 in v.items() if k2 not in ("ids", "answers")})
            collected.extend(v["answers"])
        ids = case_ids(collected)
        assert len(ids) == 400 and len(set(ids)) == 400 and set(ids) == gt_set, (variant, "merge ids")
        out = os.path.join(pred_dir, f"{variant}.jsonl")
        with open(out, "w", encoding="utf-8") as fh:
            for row in collected:
                fh.write(json.dumps(row, ensure_ascii=False) + "\n")
        report["variants"][variant] = {"config": config_key, "shards": shards, "merged_cases": len(ids),
                                        "unique_cases": len(set(ids)), "ids_match_ground_truth": True,
                                        "merged_prediction_file": os.path.basename(out)}

    base_collected, base_shards = [], []
    for k in range(4):
        name = f"AIOPS_GAMA_core_shard{k}of4"
        zp = os.path.join(a.baseline_zips, f"{name}_all.zip")
        v = verify_archive(zp, zp + ".sha256", f"{k}/4", name, "", a.private)
        assert v["manifest"]["commit"] == BASELINE_COMMIT[:7], (name, v["manifest"]["commit"])
        base_shards.append({k2: v2 for k2, v2 in v.items() if k2 not in ("ids", "answers")})
        base_collected.extend(v["answers"])
    base_ids = case_ids(base_collected)
    assert len(base_ids) == 400 and len(set(base_ids)) == 400 and set(base_ids) == gt_set, ("baseline merge ids",)
    base_out = os.path.join(pred_dir, "v1_baseline.jsonl")
    with open(base_out, "w", encoding="utf-8") as fh:
        for row in base_collected:
            fh.write(json.dumps(row, ensure_ascii=False) + "\n")
    report["baseline"] = {"commit": BASELINE_COMMIT, "shards": base_shards, "merged_cases": len(base_ids),
                          "unique_cases": len(set(base_ids)), "ids_match_ground_truth": True,
                          "merged_prediction_file": os.path.basename(base_out)}
    report["checks"] = {"ground_truth_case_count": len(gt_ids), "v2_shards": 20,
                        "v2_total_cases": 5 * 400, "baseline_shards": 4, "baseline_total_cases": 400,
                        "case_ids_identical_across_all_arms": True}
    os.makedirs(os.path.dirname(a.out), exist_ok=True)
    with open(a.out, "w", encoding="utf-8") as fh:
        json.dump(report, fh, indent=1, ensure_ascii=False)
    print("verified 20 v2 shards + 4 baseline shards; merged 6 prediction files into", pred_dir)
    print("safe verification report:", a.out)


if __name__ == "__main__":
    main()
