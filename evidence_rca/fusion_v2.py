"""Frozen EVIDENCE-RCA v2 fusion: length-normalized dominant-evidence scoring.

No ground truth, learned weight, or GAMA inference is used. See
PREREGISTRATION_EVIDENCE_RCA_V2.md for the fixed rule.
"""
from __future__ import annotations

from typing import Iterable

W_MAX = 0.85
W_MEAN = 0.05
W_TOPO = 0.10
EVIDENCE_CHANNELS = ("metric", "log", "trace")
TOPOLOGY_CHANNEL = "topology"
TOP_N = 100


def _percentiles(rows: list[dict]) -> dict[str, float]:
    n = len(rows)
    if n == 0:
        return {}
    return {r["entity"]: (n - int(r["rank"]) + 1) / n for r in rows}


def fuse_v2(result: dict) -> dict:
    """Replace v1 RRF ranking with the preregistered v2 ranking; keep channels/inventory."""
    channels = result["channels"]
    p = {c: _percentiles(channels.get(c, [])) for c in EVIDENCE_CHANNELS + (TOPOLOGY_CHANNEL,)}
    inventory = sorted(set(result["inventory"]))
    scored = []
    for e in inventory:
        pm, pl, pt = (p[c].get(e, 0.0) for c in EVIDENCE_CHANNELS)
        ev_max = max(pm, pl, pt)
        ev_mean = (pm + pl + pt) / 3.0
        topo = p[TOPOLOGY_CHANNEL].get(e, 0.0)
        score = W_MAX * ev_max + W_MEAN * ev_mean + W_TOPO * topo
        scored.append({"entity": e, "score": score, "tie": pm,
                       "_p": (pm, pl, pt, topo)})
    scored.sort(key=lambda r: (-r["score"],) + tuple(-x for x in r["_p"]) + (r["entity"],))
    ranking = [{"entity": r["entity"], "score": r["score"], "tie": r["tie"], "rank": i}
               for i, r in enumerate(scored, 1)]
    out = dict(result)
    out["ranking"] = ranking[:TOP_N]
    out["inventory"] = inventory
    return out
