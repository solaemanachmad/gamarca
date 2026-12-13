"""Core v2 temporal consistency check (label-free).

Uses onset times and topology paths already computed by the frozen core.  A candidate root is penalized
only when an entity it is supposed to explain has a measured onset clearly before the root's own onset.
No new learner, no fitted threshold on AIOps2025 labels.
"""
from __future__ import annotations

import datetime as dt
from typing import Any, Dict, List, Optional


def _parse(value: Any) -> Optional[dt.datetime]:
    if isinstance(value, dt.datetime):
        return value
    try:
        return dt.datetime.fromisoformat(str(value).replace("Z", "+00:00"))
    except (TypeError, ValueError):
        return None


def _seconds(value: Any) -> Optional[float]:
    if isinstance(value, (int, float)):
        return float(value)
    return None


def temporal_penalty(entity: str, onsets: Dict[str, Any], path: List[str], tolerance_s: float = 60.0) -> float:
    """Return 0 for neutral/unknown; positive value shows onset-order violations."""
    root = _parse(onsets.get(entity)) if onsets else None
    if root is None:
        return 0.0
    positions = {str(e): i for i, e in enumerate(path or [])}
    downstream = [str(e) for e in (path or []) if positions.get(str(e), 0) > positions.get(str(entity), 0)]
    violations = 0
    for e in downstream:
        t = _parse(onsets.get(e))
        if t is not None and (t - root).total_seconds() < -tolerance_s:
            violations += 1
    return float(violations)


def temporal_adjust(candidates: List[Dict[str, Any]], trace: Dict[str, Any], config: Dict[str, Any]) -> List[Dict[str, Any]]:
    if not config.get("enabled", False) or not candidates:
        return [c for c in candidates]
    tolerance = float(config.get("tolerance_s", 60.0))
    gamma = float(config.get("gamma", 0.25))
    onsets = trace.get("onsets") or {}
    path = trace.get("call_path") or []
    out = []
    for c in candidates:
        penalty = temporal_penalty(c["entity"], onsets, path, tolerance)
        new = dict(c)
        new["temporal_violations"] = int(penalty)
        new["score"] = round(float(c["score"]) * (1.0 / (1.0 + gamma * penalty)), 6)
        out.append(new)
    out.sort(key=lambda x: (-x["score"], x["entity"], x["type"]))
    return out
