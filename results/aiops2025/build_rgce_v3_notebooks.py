#!/usr/bin/env python3
"""Build frozen RGCE-v3 self-contained payload and CPU shard notebooks for both datasets."""
import base64
import hashlib
import json
import os
import subprocess
import sys
import zipfile

PIN = sys.argv[1]
assert len(PIN) == 40, PIN
FILES = [
    "PREREGISTRATION_EVIDENCE_RCA_V3.md",
    "schema.py",
    "config/__init__.py",
    "data/__init__.py",
    "data/loader.py",
    "data/aiops2025/__init__.py",
    "data/aiops2025/loader.py",
    "data/rca100/__init__.py",
    "data/rca100/loader.py",
    "evidence_rca/__init__.py",
    "evidence_rca/retrieval.py",
    "evidence_rca/model_v3.py",
    "scripts/__init__.py",
    "scripts/rgce_v3_worker.py",
    "tests/test_evidence_retrieval.py",
    "tests/test_rgce_v3.py",
]
out = "results/aiops2025/rgce_v3_payload.zip"
with zipfile.ZipFile(out, "w", zipfile.ZIP_DEFLATED, compresslevel=6) as z:
    for f in FILES:
        raw = subprocess.check_output(["git", "show", f"{PIN}:{f}"])
        zi = zipfile.ZipInfo(f, date_time=(2026, 12, 31, 15, 0, 0))
        zi.compress_type = zipfile.ZIP_DEFLATED
        zi.external_attr = 0o644 << 16
        z.writestr(zi, raw)
SHA = hashlib.sha256(open(out, "rb").read()).hexdigest()
open(out + ".sha256", "w").write(SHA + "  " + os.path.basename(out) + "\n")
print("payload", len(FILES), "entries", os.path.getsize(out), "bytes", SHA)

b64 = base64.b64encode(open(out, "rb").read()).decode()
chunks = [b64[i:i + 72000] for i in range(0, len(b64), 72000)]


def md(src):
    return {"cell_type": "markdown", "metadata": {}, "source": src.splitlines(True)}


def code(src):
    return {"cell_type": "code", "execution_count": None, "metadata": {}, "outputs": [], "source": src.splitlines(True)}


SPECS = [
    ("aiops2025", 20, 400, "rgce_v3_aiops", "/kaggle/input/aiops2025"),
    ("rca100", 6, 103, "rgce_v3_rca100", "/kaggle/input/datasets/solaemanachmad/rca100v1-1/RCA100v1.1"),
]
for profile, total, n_cases, slug, data_root in SPECS:
    outdir = f"results/aiops2025/{slug}_notebooks"
    os.makedirs(outdir, exist_ok=True)
    prefix = "RGCEV3_AIOPS" if profile == "aiops2025" else "RGCEV3_RCA100"
    for k in range(total):
        name = f"{prefix}_s{k:02d}of{total}"
        shard = f"{k}/{total}"
        cells = [
            md(f"""# RGCE-v3 {profile} — shard {shard}

Frozen code PIN `{PIN}`, embedded source zip SHA-256 `{SHA}`. CPU-only, output-only `/kaggle/working`; source extracts to `/kaggle/temp/rgce_v3`. No GitHub clone, no GAMA inference module, no ground-truth read.
Runner: `scripts/rgce_v3_worker.py --data {data_root} --out /kaggle/working --shard {shard} --fresh --expect-total-cases {n_cases}`.
Preregistration: `PREREGISTRATION_EVIDENCE_RCA_V3.md`.
"""),
            code(f"""import base64, glob, hashlib, json, os, shutil, subprocess, sys, time, traceback, zipfile
ROOT = "/kaggle/temp/rgce_v3"
OUT = "/kaggle/working"
EXPECTED_SHA = "{SHA}"
SHARD = "{shard}"
NAME = "{name}"
PROFILE = "{profile}"
N_CASES = {n_cases}
DATA_DEFAULT = "{data_root}"
PAYLOAD = []
"""),
        ]
        for c in chunks:
            cells.append(code(f'PAYLOAD.append("{c}")'))
        cells.append(code('''
def progress(msg):
    with open(os.path.join(OUT, "PROGRESS.txt"), "a", encoding="utf-8") as fh:
        fh.write(time.strftime("%Y-%m-%dT%H:%M:%SZ ", time.gmtime()) + msg + "\\n")
    print(msg, flush=True)

try:
    raw = base64.b64decode("".join(PAYLOAD))
    got = hashlib.sha256(raw).hexdigest()
    assert got == EXPECTED_SHA, (got, EXPECTED_SHA)
    os.makedirs("/kaggle/temp", exist_ok=True)
    zp = "/kaggle/temp/rgce_v3_payload.zip"
    progress("START extract payload")
    with open(zp, "wb") as fh:
        fh.write(raw)
    shutil.rmtree(ROOT, ignore_errors=True)
    os.makedirs(ROOT, exist_ok=True)
    with zipfile.ZipFile(zp) as z:
        z.extractall(ROOT)
    os.remove(zp)
    assert not os.path.exists(os.path.join(OUT, "rgce_v3")), "repository leaked into /kaggle/working"
    DATA = DATA_DEFAULT
    if PROFILE == "aiops2025" and not os.path.exists(os.path.join(DATA, "input.json")):
        candidates = [os.path.dirname(x) for x in glob.glob("/kaggle/input/**/input.json", recursive=True) if "ground" not in x.lower()]
        assert len(candidates) == 1, f"expected one AIOps2025 release root, found {candidates}"
        DATA = candidates[0]
    env = {**os.environ, "DATASET_PROFILE": PROFILE, "PYTHONHASHSEED": "0", "AIOPS_CACHE_FILES": "2", "RGCE_PAYLOAD_SHA": EXPECTED_SHA}
    progress("START structural test")
    p = subprocess.run([sys.executable, "-m", "pytest", "-q", "tests/test_rgce_v3.py", "tests/test_evidence_retrieval.py"], cwd=ROOT, env=env)
    assert p.returncode == 0, "RGCE-v3 unit test failed"
    progress("START runner " + SHARD)
    cmd = [sys.executable, "scripts/rgce_v3_worker.py", "--data", DATA, "--out", OUT,
           "--shard", SHARD, "--fresh", "--expect-total-cases", str(N_CASES)]
    p = subprocess.run(cmd, cwd=ROOT, env=env)
    assert p.returncode == 0, f"runner exit {p.returncode}"
    progress("DONE runner " + SHARD)
except Exception as e:
    with open(os.path.join(OUT, "ERROR.txt"), "w", encoding="utf-8") as fh:
        traceback.print_exc(file=fh)
    print("FAILED:", repr(e), flush=True)
    raise
'''))
        cells.append(code('''
import pandas as pd, json, os
manifest = json.load(open(os.path.join(OUT, NAME + ".manifest.json")))
df = pd.read_csv(os.path.join(OUT, NAME + ".csv"))
jl = [json.loads(l) for l in open(os.path.join(OUT, NAME + ".jsonl"), encoding="utf-8") if l.strip()]
ck = json.load(open(os.path.join(OUT, NAME + ".checkpoint.json")))
assert manifest["shard"] == SHARD and manifest["fresh"] and manifest["n_errors"] == 0
assert manifest["code"] == "rgce-v3-" + PROFILE and manifest["payload_sha256"] == EXPECTED_SHA
assert len(df) == len(jl) == len(set(df["case_id"].astype(str))) == len({r["case_id"] for r in jl})
assert set(manifest["cases"]) == set(df["case_id"].astype(str)) == {r["case_id"] for r in jl}
assert ck["n_completed"] == len(jl) and ck["n_errors"] == 0
assert all(r["component"] and r["ranking"] and r["reason"] for r in jl)
assert not os.path.exists(os.path.join(OUT, "evidence_rca"))
for opt in (NAME + "_all.zip", NAME + "_all.zip.sha256", NAME + ".sha256"):
    assert os.path.exists(os.path.join(OUT, opt)), opt
print("OK", NAME, "cases", len(jl), "bundle_sha256", open(os.path.join(OUT, NAME + "_all.zip.sha256")).read().strip(), flush=True)
'''))
        nb = {"cells": cells, "metadata": {"kernelspec": {"display_name": "Python 3", "language": "python", "name": "python3"},
                                           "language_info": {"name": "python", "version": "3.11"}},
              "nbformat": 4, "nbformat_minor": 5}
        with open(os.path.join(outdir, f"{name}.ipynb"), "w", encoding="utf-8") as f:
            json.dump(nb, f)
    print("generated", total, "notebooks in", outdir)
