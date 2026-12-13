"""Integrated Core v2 orchestration over the frozen baseline.

Core v2 does not modify the frozen Bayesian core.  It runs the baseline GAMA Core, normalizes hierarchy,
builds an explicit joint entity x fault diagnostic, applies fixed label-free fusion and temporal checks,
and optionally exports a re-ranked answer.  Every change is controlled by a reproducible JSON config.
"""
from __future__ import annotations

import json
import os
from typing import Any, Dict

from schema import RCAResult


def load_config(path: str) -> Dict[str, Any]:
    with open(path, encoding="utf-8") as fh:
        cfg = json.load(fh)
    if cfg.get("llm") or cfg.get("modules", "core") != "core":
        raise SystemExit("Core v2 configs must use frozen CPU core only: no LLM, modules='core'")
    return cfg


def _topology_id(case: Any, name: str) -> str:
    topo = getattr(case, "topology", None)
    if topo is not None and name in topo:
        data = topo.nodes[name]
        ent = data.get("entity")
        if ent is not None:
            return getattr(ent, "entity_id", name)
    return name


def run_case_v2(case: Any, llm: Any, config: Dict[str, Any]) -> RCAResult:
    from gama.config import Modules
    from gama.run import run_case
    from gama.core_v2.fusion import adaptive_fuse, modality_support
    from gama.core_v2.hierarchy import hierarchy_from_case
    from gama.core_v2.joint import joint_candidates
    from gama.core_v2.temporal import temporal_adjust

    result = run_case(case, llm, Modules.parse(config.get("modules", "core")))
    trace = dict(result.retrieval_stats.get("_trace") or {})
    hierarchy = hierarchy_from_case(case)
    candidates = joint_candidates(trace, hierarchy, int(config.get("max_candidates", 10)))
    support = modality_support(trace.get("evidence_by_bayes_factor") or [])
    if config.get("fusion", {}).get("enabled"):
        candidates = adaptive_fuse(candidates, trace.get("evidence_by_bayes_factor") or [], config["fusion"])
    if config.get("temporal", {}).get("enabled"):
        candidates = temporal_adjust(candidates, trace, config["temporal"])

    if config.get("allow_rerank", False) and candidates and result.predicted_entity_ids:
        top = candidates[0]
        result.predicted_entity_ids = [_topology_id(case, top["entity"])]
        result.predicted_fault_type = top["type"]
        result.confidence = float(top["score"])

    result.retrieval_stats.setdefault("_v2", {})
    result.retrieval_stats["_v2"]["config"] = config.get("name", "unknown")
    result.retrieval_stats["_v2"]["hierarchy"] = hierarchy
    result.retrieval_stats["_v2"]["joint_candidates"] = candidates
    result.retrieval_stats["_v2"]["modality_support"] = support
    trace["v2"] = result.retrieval_stats["_v2"]
    result.retrieval_stats["_trace"] = trace
    return result
