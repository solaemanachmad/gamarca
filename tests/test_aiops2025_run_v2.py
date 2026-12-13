"""End-to-end Core v2 runner on the synthetic release. No labels, no network, no LLM."""
import json
import os
import shutil
import subprocess
import sys
import tempfile

import pandas as pd

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
sys.path.insert(0, ROOT)
sys.path.insert(0, HERE)
os.environ["DATASET_PROFILE"] = "aiops2025"

import test_aiops2025 as syn  # noqa: E402


def main():
    tmp = tempfile.mkdtemp(prefix="aiops_v2_run_test_")
    try:
        rel = os.path.join(tmp, "release")
        out = os.path.join(tmp, "out")
        syn.write_release(rel)
        env = {**os.environ, "PYTHONHASHSEED": "0",
               "AIOPS_CORE_V2_CONFIG": os.path.join(ROOT, "config", "core_v2", "integrated.json")}
        cmd = [sys.executable, os.path.join(ROOT, "scripts", "aiops2025_run_v2.py"),
               "--data", rel, "--out", out, "--name", "AIOPS_CORE_V2_TEST",
               "--fresh", "--expect-total-cases", "2"]
        p = subprocess.run(cmd, capture_output=True, text=True, env=env)
        assert p.returncode == 0, p.stdout[-1000:] + p.stderr[-1000:]
        base = "AIOPS_CORE_V2_TEST"
        answers = [json.loads(x) for x in open(os.path.join(out, base + ".jsonl")) if x.strip()]
        assert len(answers) == 2 and all(x["component"] for x in answers)
        csv = pd.read_csv(os.path.join(out, base + ".csv"))
        assert len(csv) == 2 and ("error" not in csv.columns or csv["error"].isna().all())
        for col in ("component_level", "parent_service", "host_node", "taxonomy_level",
                    "joint_candidates", "modality_support", "core_v2_config"):
            assert col in csv.columns, col
        assert (csv["core_v2_config"] == "integrated").all()
        assert all(json.loads(x) for x in csv["joint_candidates"])
        for suffix in (".manifest.json", ".sha256", ".checkpoint.json", "_all.zip", "_all.zip.sha256"):
            assert os.path.exists(os.path.join(out, base + suffix)), suffix
        manifest = json.load(open(os.path.join(out, base + ".manifest.json")))
        assert manifest["fresh"] is True and manifest["n_errors"] == 0
        print("ok   core_v2_runner_synthetic_end_to_end")
        print("1/1 passed")
    finally:
        shutil.rmtree(tmp, ignore_errors=True)


if __name__ == "__main__":
    main()
