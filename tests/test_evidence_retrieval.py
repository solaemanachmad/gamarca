import datetime as dt
import subprocess
import sys
from types import SimpleNamespace

import networkx as nx

from evidence_rca.retrieval import build_candidates, log_template, service_family


def obs(entity, modality, timestamp, **payload):
    return SimpleNamespace(entity_id=entity, modality=modality, timestamp=timestamp, text=payload.pop("text", ""), payload=payload)


def test_telemetry_adapter_import_does_not_require_taxonomy():
    """Clean-payload regression: the audit must never import inference ontology."""
    code = '''
import sys
class BlockTaxonomy:
    def find_spec(self, fullname, path=None, target=None):
        if fullname in {"data.aiops2025.taxonomy", "data.rca100.taxonomy"}:
            raise ModuleNotFoundError("taxonomy intentionally absent")
sys.meta_path.insert(0, BlockTaxonomy())
from data.aiops2025.loader import Release, AIOpsCase
import data.aiops2025 as package
assert package.Release is Release
from data.loader import build_name_index
assert callable(build_name_index)
import data.rca100 as rca_package
assert rca_package.Case is not None
assert not any(m.endswith(".taxonomy") for m in sys.modules)
'''
    p = subprocess.run([sys.executable, "-c", code], capture_output=True, text=True)
    assert p.returncode == 0, p.stderr


def test_alias_and_template_normalization():
    assert service_family("checkout-7") == "checkout"
    assert service_family("tidb-pd") == "tidb-pd"
    a = log_template("pod-12 timeout 10.2.3.4 id 550e8400-e29b-41d4-a716-446655440000")
    b = log_template("pod-99 timeout 10.2.3.8 id 550e8400-e29b-41d4-a716-446655440001")
    assert a == b


def test_multisignal_retrieval_is_deterministic_and_label_free():
    onset = dt.datetime(2026, 1, 1, tzinfo=dt.timezone.utc)
    metrics = []
    for i in range(-4, 4):
        t = onset + dt.timedelta(minutes=i)
        metrics.append(obs("db-2", "metrics", t, metric="latency", value=100 if i < 0 else 900))
        metrics.append(obs("web-1", "metrics", t, metric="latency", value=10))
    logs = [obs("db-2", "logs", onset + dt.timedelta(minutes=5), text="fatal lock timeout 123"),
            obs("web-1", "logs", onset + dt.timedelta(minutes=5), text="request served")]
    traces = [obs("db-2", "traces", onset + dt.timedelta(minutes=6), duration=900_000_000, statusCode="2"),
              obs("web-1", "traces", onset + dt.timedelta(minutes=6), duration=10_000_000, statusCode="1")]
    graph = nx.DiGraph(); graph.add_edge("db-2", "web-1")
    case = SimpleNamespace(case_id="synthetic", alert=SimpleNamespace(alert_timestamp=onset), topology=graph,
                           observations={"metrics": metrics, "logs": logs, "traces": traces})
    a, b = build_candidates(case), build_candidates(case)
    assert a == b
    assert a["ranking"][0]["entity"] == "db-2"
    assert "ground_truth" not in str(a).lower()
    assert a["stats"]["metric"]["n_series"] == 2
    assert "db-2" in a["inventory"] and "web-1" in a["inventory"]
