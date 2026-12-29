#!/usr/bin/env python3
"""Verify 20 EVIDENCE-RCA retrieval audit archives and merge rankings.

Verification only: ground truth is read solely for case-ID agreement; no label
value is copied into any output. The merged ranking JSONL is private.

    python scripts/verify_evidence_retrieval_artifacts.py \
      --zips DIR/evidence_zips --gt /path/to/groundtruth.jsonl \
      --private-out /path/to/private/evidence_merged.jsonl \
      --out results/aiops2025/evidence_verification.json
"""
from __future__ import annotations

import argparse
import csv
import hashlib
import json
import os
import zipfile
from pathlib import Path

PIN_PAYLOAD = "7a842d9c2d8d1ac1d1012ad7a0599fdd64d10efb835c847e4c3742208a545108"
CODE = "evidence-rca-retrieval-audit"
N_SHARDS = 20
N_CASES = 20


def sha256_bytes(b: bytes) -> str:
    return hashlib.sha256(b).hexdigest()


def sha256_file(p: Path) -> str:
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


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--zips", required=True)
    ap.add_argument("--gt", required=True)
    ap.add_argument("--private-out", required=True)
    ap.add_argument("--out", required=True)
    ap.add_argument("--prefix", default="EVIDENCE")
    ap.add_argument("--code", default=CODE)
    ap.add_argument("--pin", default=PIN_PAYLOAD)
    args = ap.parse_args()

    zdir = Path(args.zips)
    gt_ids = [str(json.loads(l)["uuid"]) for l in open(args.gt, encoding="utf-8") if l.strip()]
    assert len(gt_ids) == len(set(gt_ids)) == N_SHARDS * N_CASES, "ground-truth case IDs"

    merged, seen, records = [], set(), []
    for s in range(N_SHARDS):
        name = f"{args.prefix}_s{s:02d}of20"
        zp = zdir / f"{name}_all.zip"
        sidep = zdir / f"{name}_all.zip.sha256"
        assert zp.exists() and sidep.exists(), (name, "missing archive or sidecar")
        external = parse_sidecar(sidep.read_text(encoding="utf-8"))
        zip_sha = sha256_file(zp)
        assert external.get(zp.name) == zip_sha, (name, "external ZIP sha mismatch")

        with zipfile.ZipFile(zp) as z:
            names = z.namelist()
            expect = {f"{name}.{ext}" for ext in ("csv", "jsonl", "manifest.json", "checkpoint.json", "sha256")} | {"PROGRESS.txt"}
            assert set(names) == expect, (name, "ZIP file set", sorted(names))
            inner = parse_sidecar(z.read(f"{name}.sha256").decode("utf-8"))
            covered = {f"{name}.{ext}" for ext in ("csv", "jsonl", "manifest.json")}
            assert set(inner) == covered, (name, "inner sidecar file set")
            for fn, digest in inner.items():
                assert digest == sha256_bytes(z.read(fn)), (name, fn, "inner sha mismatch")

            man = json.loads(z.read(f"{name}.manifest.json"))
            cp = json.loads(z.read(f"{name}.checkpoint.json"))
            assert man["shard"] == f"{s}/20" and man["code"] == args.code, (name, "shard/code")
            assert man["payload_sha256"] == args.pin, (name, "payload PIN")
            assert man["fresh"] is True and man["n_errors"] == 0 and man["errors"] == [], (name, "fresh/errors")
            assert man["n_cases"] == N_CASES, (name, "case count")
            assert cp["n_completed"] == N_CASES and cp["n_errors"] == 0 and cp["fresh"] is True, (name, "checkpoint")
            assert cp["finished"] == man["finished"], (name, "checkpoint/manifest finish")

            rows = [json.loads(l) for l in z.read(f"{name}.jsonl").decode("utf-8").splitlines() if l.strip()]
            ids = [str(r["case_id"]) for r in rows]
            assert len(ids) == len(set(ids)) == N_CASES, (name, "jsonl uniqueness")
            csv_rows = list(csv.DictReader(z.read(f"{name}.csv").decode("utf-8").splitlines()))
            assert len(csv_rows) == N_CASES, (name, "csv rows")
            assert [str(r["case_id"]) for r in csv_rows] == ids, (name, "csv/jsonl case IDs")
            assert set(ids) == set(gt_ids[s * N_CASES:(s + 1) * N_CASES]), (name, "GT case IDs")
            assert all(len(r["ranking"]) > 0 and len(r["inventory"]) >= len(r["ranking"]) for r in rows), (name, "ranking")
            assert not (set(ids) & seen), (name, "duplicate across shards")
            seen.update(ids)
            merged.extend(rows)
            records.append({"shard": s, "zip": zp.name, "zip_sha256": zip_sha,
                            "cases": N_CASES, "wall_s": man["wall_s"]})

    assert len(merged) == len(seen) == len(gt_ids) and set(seen) == set(gt_ids), "complete case coverage"
    private = Path(args.private_out)
    private.parent.mkdir(parents=True, exist_ok=True)
    assert not private.exists(), f"private output exists: {private}"
    with open(private, "w", encoding="utf-8") as fh:
        for r in merged:
            fh.write(json.dumps(r, ensure_ascii=False, separators=(",", ":")) + "\n")
    out = Path(args.out)
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(json.dumps({"n_shards": N_SHARDS, "n_cases": len(merged),
                               "payload_sha256": args.pin, "code": args.code, "shards": records}, indent=1) + "\n")
    print(json.dumps({"verified": True, "shards": N_SHARDS, "cases": len(merged)}))


if __name__ == "__main__":
    main()
