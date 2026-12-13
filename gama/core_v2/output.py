"""Core v2 diagnostic export. The benchmark submission schema is unchanged."""
from __future__ import annotations

import json
from typing import Any, Dict

from gama.core_v2.hierarchy import describe_entity, taxonomy_level


def _j(value: Any) -> str:
    return json.dumps(value, ensure_ascii=False, sort_keys=True, separators=(",", ":"))


def diagnostic_row(case_id: str, result: Any, hierarchy: Dict[str, Any], candidates: list,
                   modalities: Dict[str, Any], config: Dict[str, Any]) -> Dict[str, Any]:
    d = describe_entity(str(result.predicted_entity_ids[0]) if result.predicted_entity_ids else "", hierarchy)
    typ = str(result.predicted_fault_type or "")
    return {
        "case_id": case_id,
        "component_level": d["level"],
        "parent_service": d["parent"] or "",
        "host_node": d["host"] or "",
        "taxonomy_level": taxonomy_level(typ),
        "joint_candidates": _j(candidates),
        "modality_support": _j(modalities),
        "core_v2_config": config.get("name", "unknown"),
        "v2_top_entity": candidates[0]["entity"] if candidates else "",
        "v2_top_type": candidates[0]["type"] if candidates else "",
        "v2_top_score": candidates[0]["score"] if candidates else "",
    }
