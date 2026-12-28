"""Deterministic multi-signal RCA retrieval, independent of GAMA inference.

The only dataset dependency is the AIOps2025 telemetry adapter. No ground truth,
posterior, ontology score, or learned parameter is used here.
"""
from __future__ import annotations

import datetime as dt
import math
import re
from collections import Counter, defaultdict
from typing import Iterable

import numpy as np
import pandas as pd

RRF_K = 60
TOP_N = 100
_NUM = re.compile(r"\b[0-9a-f]{8}-[0-9a-f-]{27,}\b|\b(?:\d{1,3}\.){3}\d{1,3}\b|\b0x[0-9a-f]+\b|\b\d+(?:\.\d+)?\b", re.I)


def canonical_entity(name: str) -> str:
    """Conservative, label-free alias normalization for observed telemetry names."""
    name = re.sub(r"\s*\(deleted\)\s*$", "", str(name or "")).strip()
    return name


def service_family(name: str) -> str:
    """Pod replica suffix removal used only as an evaluation alias, never as evidence."""
    name = canonical_entity(name)
    return re.sub(r"-\d+$", "", name)


def log_template(message: str) -> str:
    text = str(message or "").lower()
    text = _NUM.sub("<num>", text)
    return re.sub(r"\s+", " ", text).strip()


def _rank_scores(scores: dict[str, float], secondary: dict[str, float] | None = None) -> list[dict]:
    """Descending score, then descending secondary (earlier onset wins), then name."""
    secondary = secondary or {}
    rows = [{"entity": e, "score": float(v), "tie": float(secondary.get(e, 0.0))} for e, v in scores.items() if np.isfinite(v)]
    rows.sort(key=lambda r: (-r["score"], -r["tie"], r["entity"]))
    for i, row in enumerate(rows, 1):
        row["rank"] = i
    return rows


def _robust_shift(pre: np.ndarray, post: np.ndarray) -> tuple[float, float]:
    """(abs(post median - pre median)/(pre MAD + floor), earliest 3-MAD crossing)."""
    pre = np.asarray(pre, dtype=float)
    post = np.asarray(post, dtype=float)
    pre, post = pre[np.isfinite(pre)], post[np.isfinite(post)]
    if not len(pre) or not len(post):
        return 0.0, 0.0
    med = float(np.median(pre))
    mad = float(np.median(np.abs(pre - med)))
    scale = max(1.4826 * mad, abs(med) * 0.01, 1e-9)
    shift = abs(float(np.median(post)) - med) / scale
    return shift, 0.0


def _metric_channel(case) -> tuple[list[dict], dict]:
    onset = case.alert.alert_timestamp
    rows = []
    for o in case.observations["metrics"]:
        p = o.payload
        rows.append((canonical_entity(o.entity_id), p.get("metric", ""), o.timestamp, float(p.get("value", np.nan))))
    if not rows:
        return [], {"n_series": 0}
    df = pd.DataFrame(rows, columns=["entity", "metric", "t", "value"]).dropna(subset=["value"])
    scores, earliest = {}, {}
    n_series = 0
    for (entity, metric), g in df.groupby(["entity", "metric"], sort=False):
        g = g.sort_values("t", kind="stable")
        pre, post = g.loc[g.t < onset, "value"].to_numpy(), g.loc[g.t >= onset, "value"].to_numpy()
        if len(pre) < 3 or len(post) < 1:
            continue
        n_series += 1
        score, _ = _robust_shift(pre, post)
        scores[entity] = max(scores.get(entity, 0.0), score)
        med = float(np.median(pre)); mad = float(np.median(np.abs(pre - med)))
        scale = max(1.4826 * mad, abs(med) * 0.01, 1e-9)
        cross = g.loc[(g.t >= onset) & ((g.value - med).abs() > 3 * scale), "t"]
        if len(cross):
            ts = cross.iloc[0]
            # Earlier onset -> larger tie value.
            value = -ts.timestamp()
            earliest[entity] = max(earliest.get(entity, -math.inf), value)
    return _rank_scores(scores, earliest), {"n_series": n_series}


def _log_channel(case) -> tuple[list[dict], dict]:
    onset = case.alert.alert_timestamp
    pre, post = defaultdict(Counter), defaultdict(Counter)
    for o in case.observations["logs"]:
        entity = canonical_entity(o.entity_id)
        if not entity:
            continue
        template = log_template(o.text)
        (pre if o.timestamp < onset else post)[entity][template] += 1
    scores = {e: float(sum(n for t, n in c.items() if t not in pre[e])) for e, c in post.items()}
    scores = {e: s for e, s in scores.items() if s > 0}
    return _rank_scores(scores), {"n_post_templates": int(sum(len(c) for c in post.values())),
                                  "n_novel_templates": int(sum(sum(1 for t in c if t not in pre[e]) for e, c in post.items()))}


def _trace_channel(case) -> tuple[list[dict], dict]:
    onset = case.alert.alert_timestamp
    grouped = defaultdict(lambda: {"pre_d": [], "post_d": [], "pre_e": [], "post_e": []})
    for o in case.observations["traces"]:
        entity = canonical_entity(o.entity_id)
        if not entity:
            continue
        p = o.payload
        side = "pre" if o.timestamp < onset else "post"
        grouped[entity][side + "_d"].append(float(p.get("duration", 0) or 0) / 1e6)
        grouped[entity][side + "_e"].append(float(p.get("statusCode") == "2"))
    scores = {}
    for e, d in grouped.items():
        duration, _ = _robust_shift(d["pre_d"], d["post_d"])
        error, _ = _robust_shift(d["pre_e"], d["post_e"])
        scores[e] = max(duration, error)
    return _rank_scores(scores), {"n_entities": len(grouped), "n_spans": sum(len(d["pre_d"]) + len(d["post_d"]) for d in grouped.values())}


def _topology_channel(case, leaders: Iterable[str]) -> tuple[list[dict], dict]:
    leaders = set(leaders)
    graph = case.topology.to_undirected(as_view=True)
    scores = {}
    for source in leaders:
        if source not in graph:
            continue
        for target in nx_single_source(graph, source):
            if target != source:
                scores[target] = max(scores.get(target, 0.0), 1.0 / (1 + nx_single_source_distance(graph, source, target)))
    return _rank_scores(scores), {"n_leaders": len(leaders), "n_propagated": len(scores)}


def nx_single_source(graph, source):
    """Small local traversal to keep this module independent of networkx imports."""
    seen, queue = {source}, [source]
    while queue:
        node = queue.pop(0)
        yield node
        for nxt in graph.neighbors(node):
            if nxt not in seen:
                seen.add(nxt); queue.append(nxt)


def nx_single_source_distance(graph, source, target):
    queue = [(source, 0)]; seen = {source}
    while queue:
        node, distance = queue.pop(0)
        if node == target:
            return distance
        for nxt in graph.neighbors(node):
            if nxt not in seen:
                seen.add(nxt); queue.append((nxt, distance + 1))
    return 10**6


def build_candidates(case) -> dict:
    """Return frozen channel rankings and unweighted reciprocal-rank fusion."""
    metric, mstats = _metric_channel(case)
    logs, lstats = _log_channel(case)
    traces, tstats = _trace_channel(case)
    leaders = [r["entity"] for channel in (metric, logs, traces) for r in channel[:10]]
    topology, pstats = _topology_channel(case, leaders)
    channels = {"metric": metric, "log": logs, "trace": traces, "topology": topology}
    fused = defaultdict(float)
    for rows in channels.values():
        for r in rows:
            fused[r["entity"]] += 1.0 / (RRF_K + r["rank"])
    ranking = _rank_scores(fused)
    inventory = sorted(set(case.topology.nodes) | set(fused))
    return {"case_id": case.case_id, "ranking": ranking[:TOP_N], "channels": {k: v[:TOP_N] for k, v in channels.items()},
            "inventory": inventory, "aliases": {e: service_family(e) for e in inventory},
            "stats": {"metric": mstats, "log": lstats, "trace": tstats, "topology": pstats,
                      "n_inventory": len(inventory), "n_fused": len(fused)}}
