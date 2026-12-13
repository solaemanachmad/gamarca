"""Synthetic, label-free tests for Core v2 additions. No AIOps2025 label is used."""
import json

import networkx as nx
import pytest

from gama.core_v2.fusion import adaptive_fuse, modality_support
from gama.core_v2.hierarchy import describe_entity, hierarchy_consistent, hierarchy_from_case
from gama.core_v2.joint import joint_candidates
from gama.core_v2.output import diagnostic_row
from gama.core_v2.run_v2 import load_config
from gama.core_v2.temporal import temporal_adjust, temporal_penalty


class E:
    def __init__(self, entity_id, entity_type, attributes=None):
        self.entity_id = entity_id
        self.entity_type = entity_type
        self.attributes = attributes or {}


class Case:
    def __init__(self):
        g = nx.DiGraph()
        g.add_node("checkoutservice", entity=E("checkoutservice", "apm.service", {"kind": "service"}))
        g.add_node("checkoutservice-2", entity=E("checkoutservice-2", "apm.service", {"kind": "pod"}))
        g.add_node("aiops-k8s-03", entity=E("aiops-k8s-03", "k8s.node", {}))
        g.add_edge("checkoutservice", "checkoutservice-2", relation=type("R", (), {"relation_type": "calls"})())
        g.add_edge("aiops-k8s-03", "checkoutservice-2", relation=type("R", (), {"relation_type": "contains"})())
        self.topology = g
        self.memberships = {"checkoutservice-2": "checkoutservice"}


@pytest.fixture
def hierarchy():
    return hierarchy_from_case(Case())


def test_hierarchy_keeps_numeric_node_name_as_node(hierarchy):
    assert describe_entity("aiops-k8s-03", hierarchy)["level"] == "node"
    pod = describe_entity("checkoutservice-2", hierarchy)
    assert pod["level"] == "pod"
    assert pod["parent"] == "checkoutservice"
    assert pod["host"] == "aiops-k8s-03"


def test_hierarchy_taxonomy_consistency(hierarchy):
    assert hierarchy_consistent("aiops-k8s-03", "node_cpu", hierarchy)
    assert not hierarchy_consistent("checkoutservice-2", "node_cpu", hierarchy)
    assert hierarchy_consistent("checkoutservice-2", "cpu_stress", hierarchy)


def test_joint_candidates_are_joint_and_level_consistent(hierarchy):
    trace = {
        "decided": {"entity": "checkoutservice", "type": "cpu_stress", "p_entity": 0.6},
        "top_hypotheses": [
            {"entity": "checkoutservice", "type": "cpu_stress", "p": 0.6},
            {"entity": "aiops-k8s-03", "type": "node_cpu", "p": 0.2},
            {"entity": "checkoutservice", "type": "node_cpu", "p": 0.15},
        ],
        "type_rank": [{"type": "jvm-cpu-stress", "p": 0.4}],
    }
    out = joint_candidates(trace, hierarchy)
    pairs = {(c["entity"], c["type"]) for c in out}
    assert ("checkoutservice", "cpu_stress") in pairs
    assert ("checkoutservice", "jvm-cpu-stress") in pairs
    trace["type_rank"] = [("jvm-cpu-stress", 0.4)]
    assert ("checkoutservice", "jvm-cpu-stress") in {(c["entity"], c["type"]) for c in joint_candidates(trace, hierarchy)}
    assert ("checkoutservice", "node_cpu") not in pairs
    assert out[0]["entity"] == "checkoutservice"


def test_fusion_uses_label_free_modality_coverage():
    evidence = [
        {"entity": "svc-a", "signal": "svc_cpu_rise", "holds": True, "log_bf": 0.5},
        {"entity": "svc-a", "signal": "log_error_template", "holds": True, "log_bf": 2.0},
        {"entity": "svc-b", "signal": "svc_cpu_rise", "holds": True, "log_bf": 0.5},
    ]
    support = modality_support(evidence)
    assert support["logs"]["n"] == 1
    cfg = {"enabled": True, "floor": 0.25, "beta": 0.5, "cap": 2.0}
    cands = [{"entity": "svc-a", "type": "erroneous-code", "score": 0.5},
             {"entity": "svc-b", "type": "cpu_stress", "score": 0.5}]
    out = adaptive_fuse(cands, evidence, cfg)
    assert out[0]["entity"] == "svc-a"
    assert out[0]["score"] > out[1]["score"]


def test_temporal_penalty_only_when_downstream_starts_earlier():
    onsets = {"svc-a": "2026-01-01T00:10:00+00:00", "svc-b": "2026-01-01T00:00:00+00:00"}
    assert temporal_penalty("svc-a", onsets, ["svc-a", "svc-b"]) == 1
    assert temporal_penalty("svc-a", {}, ["svc-a", "svc-b"]) == 0
    out = temporal_adjust([{"entity": "svc-a", "type": "cpu_stress", "score": 0.5}],
                          {"onsets": onsets, "call_path": ["svc-a", "svc-b"]},
                          {"enabled": True, "tolerance_s": 60.0, "gamma": 0.25})
    assert out[0]["score"] < 0.5


def test_diagnostic_row_is_separate_from_submission(hierarchy):
    class R:
        predicted_entity_ids = ["checkoutservice-2"]
        predicted_fault_type = "cpu_stress"
    row = diagnostic_row("u1", R(), hierarchy,
                         [{"entity": "checkoutservice-2", "type": "cpu_stress", "score": 0.5}],
                         {"metrics": {"n": 1, "weight": 0.5}}, {"name": "integrated"})
    assert row["component_level"] == "pod"
    assert row["parent_service"] == "checkoutservice"
    assert json.loads(row["joint_candidates"])[0]["type"] == "cpu_stress"


def test_config_rejects_llm(tmp_path):
    p = tmp_path / "bad.json"
    p.write_text(json.dumps({"name": "bad", "llm": True, "modules": "full"}))
    with pytest.raises(SystemExit):
        load_config(str(p))
