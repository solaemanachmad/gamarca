"""Validate the 4-way parallel Core v2 notebook family. No labels, no network, no LLM."""
import glob
import json
import os
import re

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
VARIANTS = {
    "adapter_hierarchy": ("AIOPS_CORE_V2_ADAPTER_HIER", "adapter_hierarchy.json"),
    "joint": ("AIOPS_CORE_V2_JOINT", "joint.json"),
    "fusion": ("AIOPS_CORE_V2_FUSION", "fusion.json"),
    "temporal": ("AIOPS_CORE_V2_TEMPORAL", "temporal.json"),
    "integrated": ("AIOPS_CORE_V2_INTEGRATED", "integrated.json"),
}


def source(cell):
    s = cell["source"]
    return "".join(s) if isinstance(s, list) else s


def main():
    paths = sorted(glob.glob(os.path.join(ROOT, "notebooks", "aiops2025_core_v2_*_quarter*of4.ipynb")))
    assert len(paths) == 20, len(paths)
    seen_shards = {key: set() for key in VARIANTS}
    seen_names = set()
    for path in paths:
        base = os.path.basename(path)
        m = re.match(r"aiops2025_core_v2_(.+)_quarter(\d)of4\.ipynb$", base)
        assert m, base
        key, k = m.group(1), int(m.group(2))
        assert key in VARIANTS, base
        name, cfg = VARIANTS[key]
        expected_name = f"{name}_Q{k}"
        assert expected_name not in seen_names, expected_name
        seen_names.add(expected_name)
        seen_shards[key].add(k)
        nb = json.load(open(path, encoding="utf-8"))
        assert nb["nbformat"] == 4 and len(nb["cells"]) == 4, base
        setup, run, verify = [source(nb["cells"][i]) for i in (1, 2, 3)]
        assert 'REF = "PENDING_PARALLEL_SHA"' in setup or re.search(r'REF = "[0-9a-f]{40}"', setup), base
        assert 'ROOT = "/kaggle/temp/gamarca"' in setup, base
        assert 'OUT = "/kaggle/working"' in setup, base
        assert 'shutil.rmtree(ROOT, ignore_errors=True)' in setup, base
        assert '"--shard", SHARD' in run, base
        assert f'SHARD = "{k}/4"' in run, base
        assert f'NAME = "{expected_name}"' in run, base
        assert f'config/core_v2/{cfg}' in run, base
        assert "--fresh" in run and '"--expect-total-cases", "400"' in run, base
        assert 'OUT = "/kaggle/working"' in run, base
        assert 'not os.path.exists(os.path.join(OUT, "gamarca"))' in verify, base
        assert 'm["n_cases_this_shard"] == 100' in verify, base
        assert 'len(ids) == 100 and len(set(ids)) == 100' in verify, base
        assert 'cp["n_completed"] == 100' in verify, base
        assert f'df["core_v2_config"] == "{key}"' in verify, base
    for key, shards in seen_shards.items():
        assert shards == set(range(4)), (key, sorted(shards))
    print(f"ok   verified {len(paths)} parallel notebooks across {len(VARIANTS)} variants")
    print("20/20 notebooks valid; 4 shards of 100 per variant; repo cloned to /kaggle/temp")


if __name__ == "__main__":
    main()
