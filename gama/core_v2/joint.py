"""Core v2 joint entity x fault diagnostic ranking (label-free).

Reads the posterior candidates already computed by the frozen core and exported in
``RCAResult.retrieval_stats['_trace']``. It never reruns inference and never opens labels.
"""
from __future__ import annotations

from typing import Any, Dict, List

from gama.core_v2.hierarchy import describe_entity, hierarchy_consistent, normalize_entity


def _as_float(x: Any) -> float:
    try:
        return max(0.0, float(x))
    except (TypeError, ValueError):
        return 0.0


def _field(item: Any, key: str, index: int, default: Any = None) -> Any:
    """The frozen trace stores top hypotheses as dicts and type_rank as (type, p) tuples."""
    if isinstance(item, dict):
        return item.get(key, default)
    if isinstance(item, (list, tuple)) and len(item) > index:
        return item[index]
    return default


def joint_candidates(trace: Dict[str, Any], hierarchy: Dict[str, Any], max_candidates: int = 10) -> List[Dict[str, Any]]:
    """Build a de-duplicated joint ranking from baseline posterior diagnostics."""
    decided = trace.get("decided") or {}
    base_entity = normalize_entity(str(decided.get("entity") or ""), hierarchy)
    base_p = _as_float(decided.get("p_entity"))
    scores: Dict[tuple, float] = {}

    for item in trace.get("top_hypotheses") or []:
        ent = normalize_entity(str(_field(item, "entity", 0, "") or ""), hierarchy)
        typ = str(_field(item, "type", 1, "") or "")
        p = _as_float(_field(item, "p", 2, 0.0))
        if ent and typ:
            key = (ent, typ)
            scores[key] = max(scores.get(key, 0.0), p)

    for item in trace.get("type_rank") or []:
        typ = str(_field(item, "type", 0, "") or "")
        cond = _as_float(_field(item, "p", 1, 0.0))
        if base_entity and typ:
            key = (base_entity, typ)
            scores[key] = max(scores.get(key, 0.0), base_p * cond)

    typ = str(decided.get("type") or "")
    if base_entity and typ:
        scores.setdefault((base_entity, typ), base_p)

    out = []
    for (ent, typ), score in scores.items():
        if not hierarchy_consistent(ent, typ, hierarchy):
            continue
        info = describe_entity(ent, hierarchy)
        out.append({"entity": ent, "type": typ, "score": round(score, 6),
                    "level": info["level"], "parent": info["parent"], "host": info["host"]})
    out.sort(key=lambda x: (-x["score"], x["entity"], x["type"]))
    return out[:max_candidates]
