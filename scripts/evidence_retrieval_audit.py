#!/usr/bin/env python3
"""Run the frozen EVIDENCE-RCA retrieval audit. Never reads ground truth."""
from __future__ import annotations

import argparse
import contextlib
import hashlib
import json
import os
import sys
import time
import traceback
import zipfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))


def sha256(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as f:
        for chunk in iter(lambda: f.read(1024 * 1024), b""):
            h.update(chunk)
    return h.hexdigest()


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--data", required=True)
    ap.add_argument("--out", required=True)
    ap.add_argument("--shard", default="0/1")
    ap.add_argument("--fresh", action="store_true")
    ap.add_argument("--expect-total-cases", type=int, default=400)
    args = ap.parse_args()
    out = Path(args.out); out.mkdir(parents=True, exist_ok=True)
    n, total = map(int, args.shard.split("/"))
    assert 0 <= n < total
    name = f"EVIDENCE_s{n:02d}of{total}"
    jsonl = out / f"{name}.jsonl"; csv = out / f"{name}.csv"
    manifest = out / f"{name}.manifest.json"; checkpoint = out / f"{name}.checkpoint.json"
    progress = out / "PROGRESS.txt"
    if args.fresh:
        for p in (jsonl, csv, manifest, checkpoint):
            if p.exists(): p.unlink()
    from data.aiops2025.loader import Release
    from evidence_rca.retrieval import build_candidates
    release = Release(args.data); specs = release.cases()
    assert len(specs) == args.expect_total_cases, (len(specs), args.expect_total_cases)
    # Contiguous shards, identical to prior benchmark execution.
    bounds = [(len(specs) * k) // total for k in range(total + 1)]
    specs = specs[bounds[n]:bounds[n + 1]]
    started = time.time(); rows = []; errors = []
    with progress.open("a", encoding="utf-8") as pf, jsonl.open("a", encoding="utf-8") as jf:
        for i, spec in enumerate(specs, 1):
            t0 = time.time()
            try:
                case = __import__("data.aiops2025.loader", fromlist=["AIOpsCase"]).AIOpsCase(release, spec)
                result = build_candidates(case)
                row = {"case_id": result["case_id"], "n_candidates": len(result["ranking"]),
                       "n_inventory": result["stats"]["n_inventory"], "n_channel_entities": result["stats"]["n_fused"],
                       "n_metric_series": result["stats"]["metric"]["n_series"],
                       "n_log_novel_templates": result["stats"]["log"]["n_novel_templates"],
                       "n_trace_spans": result["stats"]["trace"]["n_spans"], "wall_s": time.time() - t0}
                rows.append(row); jf.write(json.dumps(result, separators=(",", ":")) + "\n"); jf.flush()
                pf.write(f"{i}/{len(specs)} {spec['uuid']} candidates={row['n_candidates']} inventory={row['n_inventory']} s={row['wall_s']:.1f}\n"); pf.flush()
            except Exception as exc:
                errors.append({"case_id": spec["uuid"], "error": repr(exc)})
                pf.write(f"ERROR {spec['uuid']} {exc!r}\n"); pf.flush()
    import pandas as pd
    pd.DataFrame(rows).to_csv(csv, index=False)
    finished = time.time()
    m = {"arm": "evidence_rca_retrieval_audit", "shard": args.shard, "cases": [r["case_id"] for r in rows],
         "n_cases": len(rows), "n_errors": len(errors), "errors": errors, "fresh": args.fresh, "check": False,
         "started": started, "finished": finished, "wall_s": finished - started,
         "payload_sha256": os.environ.get("EVIDENCE_PAYLOAD_SHA", ""), "code": "evidence-rca-retrieval-audit"}
    manifest.write_text(json.dumps(m, indent=1) + "\n", encoding="utf-8")
    checkpoint.write_text(json.dumps({"n_completed": len(rows), "n_errors": len(errors), "fresh": args.fresh,
                                      "finished": finished}, indent=1) + "\n", encoding="utf-8")
    if errors:
        raise SystemExit(f"{len(errors)} case(s) failed")
    side = out / f"{name}.sha256"
    side.write_text("".join(f"{sha256(p)}  {p.name}\n" for p in (jsonl, csv, manifest)), encoding="utf-8")
    archive = out / f"{name}_all.zip"
    with zipfile.ZipFile(archive, "w", zipfile.ZIP_DEFLATED) as z:
        for p in (jsonl, csv, manifest, checkpoint, side, progress): z.write(p, p.name)
    (out / f"{name}_all.zip.sha256").write_text(f"{sha256(archive)}  {archive.name}\n", encoding="utf-8")
    print(json.dumps({"status": "VERIFIED", "cases": len(rows), "errors": 0, "archive": str(archive)}))


if __name__ == "__main__":
    main()
