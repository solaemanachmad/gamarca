import subprocess
import sys

from evidence_rca.fusion_v2 import fuse_v2, W_MAX, W_MEAN, W_TOPO


def test_v2_worker_import_does_not_require_taxonomy():
    code = '''
import sys
class BlockTaxonomy:
    def find_spec(self, fullname, path=None, target=None):
        if fullname in {"data.aiops2025.taxonomy", "data.rca100.taxonomy"}:
            raise ModuleNotFoundError("taxonomy intentionally absent")
sys.meta_path.insert(0, BlockTaxonomy())
import scripts.evidence_retrieval_audit_v2 as worker
from evidence_rca.fusion_v2 import fuse_v2
assert callable(worker.main) and callable(fuse_v2)
assert not any(m.endswith(".taxonomy") for m in sys.modules)
'''
    p = subprocess.run([sys.executable, "-c", code], capture_output=True, text=True)
    assert p.returncode == 0, p.stderr


def _chan(entities):
    return [{"entity": e, "score": 1.0, "tie": 0.0, "rank": i} for i, e in enumerate(entities, 1)]


def test_dominant_evidence_preserves_sharp_metric_leader():
    # metric: 10 entities, a is rank 1 (p=1.0); b is rank 2 (p=0.9)
    # log/trace: 5 entities each, a absent; b rank 5 (p=0.2)
    # topology: 10 entities, a rank 1 (p=1.0), b rank 2 (p=0.9)
    topo = ["t%d" % i for i in range(10)]
    topo[0] = "a"; topo[1] = "b"
    result = {
        "case_id": "synthetic",
        "channels": {"metric": _chan(["a", "b"] + ["m%d" % i for i in range(8)]),
                     "log": _chan(["l%d" % i for i in range(4)] + ["b"]),
                     "trace": _chan(["r%d" % i for i in range(4)] + ["b"]),
                     "topology": _chan(topo)},
        "inventory": sorted({"a", "b", "m0", "l0", "r0", "t9"}),
        "aliases": {}, "stats": {}, "ranking": [],
    }
    v2 = fuse_v2(result)
    assert v2["channels"] == result["channels"]
    assert v2["ranking"][0]["entity"] == "a"
    assert len(v2["ranking"]) == len(result["inventory"])
    assert [r["rank"] for r in v2["ranking"]] == list(range(1, len(v2["ranking"]) + 1))
    assert abs(v2["ranking"][0]["score"] - (W_MAX * 1.0 + W_MEAN / 3 + W_TOPO * 1.0)) < 1e-12
    assert fuse_v2(result) == v2


def test_empty_channels_and_deterministic_tiebreak():
    result = {"case_id": "empty", "channels": {"metric": [], "log": [], "trace": [], "topology": []},
              "inventory": ["z", "a", "m"], "aliases": {}, "stats": {}, "ranking": []}
    v2 = fuse_v2(result)
    assert [r["entity"] for r in v2["ranking"]] == ["a", "m", "z"]
    assert all(r["score"] == 0.0 for r in v2["ranking"])
