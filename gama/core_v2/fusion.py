"""Core v2 deterministic adaptive evidence fusion (label-free).

The frozen core extracts all evidence; this module only reweights the *exported* joint candidates by
how much usable evidence each modality contributes in this case.  Constants are fixed in the reproducible
config and were not fitted to AIOps2025 labels.
"""
from __future__ import annotations

from typing import Any, Dict, List

MODALITIES = ("metrics", "events", "logs", "traces")


def signal_modality(signal: str) -> str:
    s = str(signal)
    if s.startswith("ev_"):
        return "events"
    if s.startswith(("log_", "msg_")) or s == "message":
        return "logs"
    if s.startswith(("http", "ohttp", "omsg_", "trace_")) or s == "error_spans" or s.split("_")[0] in ("db", "redis", "queue"):
        return "traces"
    return "metrics"


def modality_support(evidence: List[Dict[str, Any]]) -> Dict[str, Dict[str, float]]:
    """Per modality: number of holding items and total absolute log Bayes factor support."""
    out = {m: {"n": 0.0, "weight": 0.0} for m in MODALITIES}
    for e in evidence or []:
        if not isinstance(e, dict) or not e.get("holds"):
            continue
        m = signal_modality(e.get("signal", ""))
        try:
            w = abs(float(e.get("log_bf", 0.0)))
        except (TypeError, ValueError):
            w = 0.0
        out[m]["n"] += 1.0
        out[m]["weight"] += w
    return out


def modality_reliability(support: Dict[str, Dict[str, float]], floor: float = 0.25) -> Dict[str, float]:
    """Shrunk share of evidence per modality; no evidence means all modalities are neutral."""
    counts = {m: support[m]["n"] for m in MODALITIES}
    total = sum(counts.values())
    if total <= 0:
        return {m: 1.0 for m in MODALITIES}
    denom = total + floor * len(MODALITIES)
    return {m: (counts[m] + floor) / denom for m in MODALITIES}


def adaptive_fuse(candidates: List[Dict[str, Any]], evidence: List[Dict[str, Any]], config: Dict[str, Any]) -> List[Dict[str, Any]]:
    """Reweight candidate scores by modality reliability and entity-local support.

    The baseline score is retained when the candidate has no local evidence or when fusion is disabled.
    """
    if not config.get("enabled", False) or not candidates:
        return [c for c in candidates]
    floor = float(config.get("floor", 0.25))
    beta = float(config.get("beta", 0.15))
    cap = float(config.get("cap", 2.0))
    support = modality_support(evidence)
    reliability = modality_reliability(support, floor=floor)
    out = []
    for c in candidates:
        related = {c.get("entity"), c.get("parent"), c.get("host")} - {None, ""}
        local = 0.0
        for e in evidence or []:
            if not isinstance(e, dict) or not e.get("holds") or e.get("entity") not in related:
                continue
            try:
                bf = float(e.get("log_bf", 0.0))
            except (TypeError, ValueError):
                continue
            if bf > 0:
                local += reliability[signal_modality(e.get("signal", ""))] * min(bf, cap)
        factor = 1.0 + beta * local / (1.0 + local)
        new = dict(c)
        new["score"] = round(float(c["score"]) * factor, 6)
        new["fusion_support"] = round(local, 4)
        out.append(new)
    out.sort(key=lambda x: (-x["score"], x["entity"], x["type"]))
    return out
