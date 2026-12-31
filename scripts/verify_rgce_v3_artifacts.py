#!/usr/bin/env python3
"""Verify frozen RGCE-v3 archives for AIOps2025 or RCA100 and merge rankings.

Ground truth is read only for case-ID agreement; no label value is copied into
any output. The merged ranking JSONL is private.
"""
from __future__ import annotations

import argparse
import csv
import hashlib
import json
import os
import zipfile
from pathlib import Path

PAYLOAD_PIN = "3d17c836f9e04cbc5698faed6b9c1fa93f940a25bbcfb4519c8a2ab8219f3ddd"


def sha256_bytes(b: bytes) -> str:
    return hashlib.sha256(b).hexdigest()


def sha256_file(p: Path) -> str:
    h = hashlib.sha256()
    with p.open("rb") as f:
        for chunk in iter(lambda: f.read(1 << 20), b""):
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
    ap.add_argument("--gt-ids", required=True, help="JSON list of expected case IDs, or a manifest.txt line list")
    ap.add_argument("--private-out", required=True)
    ap.add_argument("--out", required=True)
    ap.add_argument("--prefix", required=True)
    ap.add_argument("--code", required=True)
    ap.add_argument("--pin", default=PAYLOAD_PIN)
    ap.add_argument("--total-shards", type=int, required=True)
    args = ap.parse_args()

    zdir = Path(args.zips)
    gt_path = Path(args.gt_ids)
    if gt_path.suffix == ".json":
        gt_ids = [str(x) for x in json.loads(gt_path.read_text(encoding="utf-8"))]
    else:
        gt_ids = [line.strip() for line in gt_path.read_text(encoding="utf-8").splitlines() if line.strip()]
    assert len(gt_ids) == len(set(gt_ids)), "duplicate GT case IDs"

    total = args.total_shards
    bounds = [(len(gt_ids) * k) // total for k in range(total + 1)]
    merged, seen, records = [], set(), []
    for s in range(total):
        n_expected = bounds[s + 1] - bounds[s]
        name = f"{args.prefix}_s{s:02d}of{total}"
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
            assert man["shard"] == f"{s}/{total}" and man["code"] == args.code, (name, "shard/code")
            assert man["payload_sha256"] == args.pin, (name, "payload PIN")
            assert man["fresh"] is True and man["n_errors"] == 0 and man["errors"] == [], (name, "fresh/errors")
            assert man["n_cases"] == n_expected, (name, "case count", man["n_cases"], n_expected)
            assert cp["n_completed"] == n_expected and cp["n_errors"] == 0 and cp["fresh"] is True, (name, "checkpoint")
            assert cp["finished"] == man["finished"], (name, "checkpoint/manifest finish")

            rows = [json.loads(l) for l in z.read(f"{name}.jsonl").decode("utf-8").splitlines() if l.strip()]
            ids = [str(r["case_id"]) for r in rows]
            assert len(ids) == len(set(ids)) == n_expected, (name, "jsonl uniqueness")
            csv_rows = list(csv.DictReader(z.read(f"{name}.csv").decode("utf-8").splitlines()))
            assert len(csv_rows) == n_expected, (name, "csv rows")
            assert [str(r["case_id"]) for r in csv_rows] == ids, (name, "csv/jsonl case IDs")
            assert set(ids) == set(gt_ids[bounds[s]:bounds[s + 1]]), (name, "GT case IDs")
            assert all(len(r["ranking"]) > 0 and len(r["inventory"]) >= len(r["ranking"]) for r in rows), (name, "ranking")
            assert all(r["component"] and r["reason"] for r in rows), (name, "component/reason")
            assert not (set(ids) & seen), (name, "duplicate across shards")
            seen.update(ids)
            merged.extend(rows)
            records.append({"shard": s, "zip": zp.name, "zip_sha256": zip_sha,
                            "cases": n_expected, "wall_s": man["wall_s"]})

    assert len(merged) == len(seen) == len(gt_ids), "complete case coverage"
    private = Path(args.private_out)
    private.parent.mkdir(parents=True, exist_ok=True)
    assert not private.exists(), f"private output exists: {private}"
    with private.open("w", encoding="utf-8") as fh:
        for r in merged:
            fh.write(json.dumps(r, ensure_ascii=False, separators=(",", ":")) + "\n")
    out = Path(args.out)
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(json.dumps({"n_shards": total, "n_cases": len(merged),
                               "payload_sha256": args.pin, "code": args.code, "shards": records}, indent=1) + "\n", encoding="utf-8")
    print(json.dumps({"verified": True, "shards": total, "cases": len(merged)}))


if __name__ == "__main__":
    main()
