#!/usr/bin/env python3
"""Run frozen RGCE-v3 on RCA100 or AIOps2025. Never reads ground truth."""
from __future__ import annotations

import argparse
import hashlib
import json
import os
import sys
import time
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


def load_cases(profile: str, data: str):
    if profile == "aiops2025":
        from data.aiops2025.loader import AIOpsCase, Release
        release = Release(data)
        specs = release.cases()
        return [("aiops2025", release, spec) for spec in specs]
    if profile == "rca100":
        import config
        from data.rca100.loader import Case, list_case_ids
        config.DATASET_ROOT = data
        config.CASES_DIR = os.path.join(data, "cases")
        config.MANIFEST_PATH = os.path.join(data, "manifest.txt")
        ids = list_case_ids()
        return [("rca100", config.CASES_DIR, cid) for cid in ids]
    raise SystemExit(f"unknown DATASET_PROFILE {profile!r}")


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--data", required=True)
    ap.add_argument("--out", required=True)
    ap.add_argument("--shard", default="0/1")
    ap.add_argument("--fresh", action="store_true")
    ap.add_argument("--expect-total-cases", type=int, required=True)
    args = ap.parse_args()
    profile = os.environ.get("DATASET_PROFILE", "aiops2025")
    out = Path(args.out); out.mkdir(parents=True, exist_ok=True)
    n, total = map(int, args.shard.split("/"))
    assert 0 <= n < total
    prefix = "RGCEV3_AIOPS" if profile == "aiops2025" else "RGCEV3_RCA100"
    name = f"{prefix}_s{n:02d}of{total}"
    jsonl = out / f"{name}.jsonl"; csv = out / f"{name}.csv"
    manifest = out / f"{name}.manifest.json"; checkpoint = out / f"{name}.checkpoint.json"
    progress = out / "PROGRESS.txt"
    if args.fresh:
        for p in (jsonl, csv, manifest, checkpoint):
            if p.exists():
                p.unlink()

    from evidence_rca.model_v3 import predict
    specs = load_cases(profile, args.data)
    assert len(specs) == args.expect_total_cases, (len(specs), args.expect_total_cases)
    bounds = [(len(specs) * k) // total for k in range(total + 1)]
    specs = specs[bounds[n]:bounds[n + 1]]
    started = time.time(); rows = []; errors = []
    with progress.open("a", encoding="utf-8") as pf, jsonl.open("a", encoding="utf-8") as jf:
        for i, spec in enumerate(specs, 1):
            t0 = time.time()
            try:
                if spec[0] == "aiops2025":
                    from data.aiops2025.loader import AIOpsCase
                    case = AIOpsCase(spec[1], spec[2])
                    cid = spec[2]["uuid"]
                else:
                    case = __import__("data.rca100.loader", fromlist=["Case"]).Case(spec[2], cases_dir=spec[1])
                    cid = spec[2]
                result = predict(case)
                result["case_id"] = cid
                row = {"case_id": cid, "arm": result["arm"],
                       "component": result["component"], "n_candidates": len(result["ranking"]),
                       "n_inventory": len(result["inventory"]),
                       "max_metric_shift": result["stats"]["max_metric_shift"],
                       "n_metric_series": result["stats"]["n_metric_series"],
                       "wall_s": time.time() - t0}
                rows.append(row)
                jf.write(json.dumps(result, separators=(",", ":")) + "\n"); jf.flush()
                pf.write(f"{i}/{len(specs)} {cid} arm={result['arm']} comp={result['component']} "
                         f"inv={row['n_inventory']} s={row['wall_s']:.1f}\n"); pf.flush()
            except Exception as exc:
                errors.append({"case_id": spec[-1], "error": repr(exc)})
                pf.write(f"ERROR {spec[-1]} {exc!r}\n"); pf.flush()
    import pandas as pd
    pd.DataFrame(rows).to_csv(csv, index=False)
    finished = time.time()
    m = {"arm": "rgce_v3", "profile": profile, "shard": args.shard, "cases": [r["case_id"] for r in rows],
         "n_cases": len(rows), "n_errors": len(errors), "errors": errors, "fresh": args.fresh, "check": False,
         "started": started, "finished": finished, "wall_s": finished - started,
         "payload_sha256": os.environ.get("RGCE_PAYLOAD_SHA", ""), "code": "rgce-v3-" + profile}
    manifest.write_text(json.dumps(m, indent=1) + "\n", encoding="utf-8")
    checkpoint.write_text(json.dumps({"n_completed": len(rows), "n_errors": len(errors), "fresh": args.fresh,
                                      "finished": finished}, indent=1) + "\n", encoding="utf-8")
    if errors:
        raise SystemExit(f"{len(errors)} case(s) failed")
    side = out / f"{name}.sha256"
    side.write_text("".join(f"{sha256(p)}  {p.name}\n" for p in (jsonl, csv, manifest)), encoding="utf-8")
    archive = out / f"{name}_all.zip"
    with zipfile.ZipFile(archive, "w", zipfile.ZIP_DEFLATED) as z:
        for p in (jsonl, csv, manifest, checkpoint, side, progress):
            z.write(p, p.name)
    (out / f"{name}_all.zip.sha256").write_text(f"{sha256(archive)}  {archive.name}\n", encoding="utf-8")
    print(json.dumps({"status": "VERIFIED", "profile": profile, "cases": len(rows), "errors": 0,
                      "archive": str(archive)}))


if __name__ == "__main__":
    main()
