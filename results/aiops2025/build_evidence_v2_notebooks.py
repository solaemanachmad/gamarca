#!/usr/bin/env python3
"""Build frozen EVIDENCE-RCA v2 self-contained payload and 20 CPU shard notebooks."""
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
    "PREREGISTRATION_EVIDENCE_RCA_V2.md",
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
    "evidence_rca/fusion_v2.py",
    "scripts/__init__.py",
    "scripts/evidence_retrieval_audit_v2.py",
    "scripts/evidence_retrieval_evaluate.py",
    "tests/test_evidence_retrieval.py",
    "tests/test_evidence_fusion_v2.py",
]
out = "results/aiops2025/evidence_v2_payload.zip"
with zipfile.ZipFile(out, "w", zipfile.ZIP_DEFLATED, compresslevel=6) as z:
    for f in FILES:
        raw = subprocess.check_output(["git", "show", f"{PIN}:{f}"])
        zi = zipfile.ZipInfo(f, date_time=(2026, 12, 29, 13, 0, 0))
        zi.compress_type = zipfile.ZIP_DEFLATED
        zi.external_attr = 0o644 << 16
        z.writestr(zi, raw)
SHA = hashlib.sha256(open(out, "rb").read()).hexdigest()
open(out + ".sha256", "w").write(SHA + "  " + os.path.basename(out) + "\n")
print("payload", len(FILES), "entries", os.path.getsize(out), "bytes", SHA)

b64 = base64.b64encode(open(out, "rb").read()).decode()
chunks = [b64[i:i + 72000] for i in range(0, len(b64), 72000)]
OUTDIR = "results/aiops2025/evidence_v2_notebooks"
os.makedirs(OUTDIR, exist_ok=True)


def md(src):
    return {"cell_type": "markdown", "metadata": {}, "source": src.splitlines(True)}


def code(src):
    return {"cell_type": "code", "execution_count": None, "metadata": {}, "outputs": [], "source": src.splitlines(True)}


for k in range(20):
    name = f"EVIDENCEV2_s{k:02d}of20"
    shard = f"{k}/20"
    cells = [
        md(f"""# AIOps2025 EVIDENCE-RCA v2 fusion audit — shard {shard} (20 cases)

Frozen code PIN `{PIN}`, embedded source zip SHA-256 `{SHA}`. CPU-only, output-only `/kaggle/working`; source extracts to `/kaggle/temp/evidence_rca`. No GitHub clone and no GAMA inference module in the payload.
Runner: `scripts/evidence_retrieval_audit_v2.py --data /kaggle/input/aiops2025 --out /kaggle/working --shard {shard} --fresh --expect-total-cases 400`.
No ground truth is opened. Preregistration: `PREREGISTRATION_EVIDENCE_RCA_V2.md`.
"""),
        code(f"""import base64, glob, hashlib, json, os, shutil, subprocess, sys, time, traceback, zipfile
ROOT = "/kaggle/temp/evidence_rca"
OUT = "/kaggle/working"
EXPECTED_SHA = "{SHA}"
SHARD = "{shard}"
NAME = "{name}"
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
    zp = "/kaggle/temp/evidence_rca_payload.zip"
    progress("START extract payload")
    with open(zp, "wb") as fh:
        fh.write(raw)
    shutil.rmtree(ROOT, ignore_errors=True)
    os.makedirs(ROOT, exist_ok=True)
    with zipfile.ZipFile(zp) as z:
        z.extractall(ROOT)
    os.remove(zp)
    assert not os.path.exists(os.path.join(OUT, "gamarca")), "repository leaked into /kaggle/working"
    DATA = "/kaggle/input/aiops2025"
    if not os.path.exists(os.path.join(DATA, "input.json")):
        candidates = [os.path.dirname(x) for x in glob.glob("/kaggle/input/**/input.json", recursive=True) if "ground" not in x.lower()]
        assert len(candidates) == 1, f"expected one AIOps2025 release root, found {candidates}"
        DATA = candidates[0]
    env = {**os.environ, "DATASET_PROFILE": "aiops2025", "PYTHONHASHSEED": "0", "AIOPS_CACHE_FILES": "2", "EVIDENCE_PAYLOAD_SHA": EXPECTED_SHA}
    progress("START structural test")
    p = subprocess.run([sys.executable, "-m", "pytest", "-q", "tests/test_evidence_retrieval.py", "tests/test_evidence_fusion_v2.py"], cwd=ROOT, env=env)
    assert p.returncode == 0, "evidence v2 unit test failed"
    progress("START runner " + SHARD)
    cmd = [sys.executable, "scripts/evidence_retrieval_audit_v2.py", "--data", DATA, "--out", OUT,
           "--shard", SHARD, "--fresh", "--expect-total-cases", "400"]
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
assert manifest["code"] == "evidence-rca-v2" and manifest["payload_sha256"] == EXPECTED_SHA
assert len(df) == 20 and df["case_id"].nunique() == 20
assert len(jl) == 20 and len({r["case_id"] for r in jl}) == 20
assert set(manifest["cases"]) == set(df["case_id"].astype(str)) == {r["case_id"] for r in jl}
assert ck["n_completed"] == 20 and ck["n_errors"] == 0
assert all(1 <= r["stats"]["n_inventory"] and r["ranking"] for r in jl)
assert all(len(r["ranking"]) <= 100 for r in jl)
assert not os.path.exists(os.path.join(OUT, "evidence_rca"))
for opt in (NAME + "_all.zip", NAME + "_all.zip.sha256", NAME + ".sha256"):
    assert os.path.exists(os.path.join(OUT, opt)), opt
print("OK", NAME, "cases", len(df), "bundle_sha256", open(os.path.join(OUT, NAME + "_all.zip.sha256")).read().strip(), flush=True)
'''))
    nb = {"cells": cells, "metadata": {"kernelspec": {"display_name": "Python 3", "language": "python", "name": "python3"},
                                       "language_info": {"name": "python", "version": "3.11"}},
          "nbformat": 4, "nbformat_minor": 5}
    with open(os.path.join(OUTDIR, f"{name}.ipynb"), "w", encoding="utf-8") as f:
        json.dump(nb, f)
print("generated", len(os.listdir(OUTDIR)), "notebooks, cells/nb", len(cells),
      "size/nb", os.path.getsize(os.path.join(OUTDIR, "EVIDENCEV2_s00of20.ipynb")))
