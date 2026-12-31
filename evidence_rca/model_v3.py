"""RGCE-v3: Reliability-Gated Causal Evidence RCA.

Deterministic, label-free, CPU-only, independent of GAMA inference.
Frozen inputs: evidence_rca/retrieval.py::build_candidates (v1 channels).
All constants are fixed in PREREGISTRATION_EVIDENCE_RCA_V3.md.
"""
from __future__ import annotations

import datetime as dt
import math
from collections import defaultdict

import numpy as np

from evidence_rca.retrieval import _robust_shift, build_candidates, canonical_entity, log_template, service_family

# Frozen preregistered constants
METRIC_STRONG_MAD = 3.0
MIN_METRIC_SERIES = 3
TOP_SYMPTOMS = 5
POOL_SIZE = 30
ALPHA_PROP = 0.25
BETA_ONSET = 0.15
GAMMA_FAMILY = 0.10
TDP_METRIC_MIX = 0.15
TDP_LEADERS = 10
MAX_TRACE_STEPS = 5
TOP_N = 100


def _percentiles(rows: list[dict]) -> dict[str, float]:
    n = len(rows)
    if not n:
        return {}
    return {r["entity"]: (n - r["rank"] + 1) / n for r in rows}


def _directed_dist(graph, source: str, target: str) -> int:
    """Shortest directed path length; falls back to undirected iff graph has no edges."""
    if source == target:
        return 0
    directed = bool(getattr(graph, "is_directed", lambda: False)())
    if source not in graph or target not in graph:
        return 10**6
    queue = [(source, 0)]
    seen = {source}
    while queue:
        node, d = queue.pop(0)
        for nxt in graph.successors(node) if directed else graph.neighbors(node):
            if nxt == target:
                return d + 1
            if nxt not in seen:
                seen.add(nxt)
                queue.append((nxt, d + 1))
    # Only if the graph has no directed edges at all, use undirected reachability.
    if directed and graph.number_of_edges() == 0:
        uq = [(source, 0)]
        useen = {source}
        while uq:
            node, d = uq.pop(0)
            for nxt in graph.neighbors(node):
                if nxt == target:
                    return d + 1
                if nxt not in useen:
                    useen.add(nxt)
                    uq.append((nxt, d + 1))
    return 10**6


def _metric_diagnostics(case) -> tuple[float, int, dict[str, float], dict[str, dt.datetime], dict[str, str]]:
    """Label-free metric strength, series count, per-entity max shift, onset, and top metric name."""
    onset = case.alert.alert_timestamp
    series = defaultdict(list)
    for o in case.observations["metrics"]:
        p = o.payload
        series[(canonical_entity(o.entity_id), str(p.get("metric", "")))].append(
            (o.timestamp, float(p.get("value", np.nan)))
        )
    max_shift, n_series = 0.0, 0
    shift_by_entity: dict[str, float] = {}
    onset_by_entity: dict[str, dt.datetime] = {}
    metric_by_entity: dict[str, str] = {}
    for (entity, metric), vals in series.items():
        vals = sorted((t, v) for t, v in vals if np.isfinite(v))
        pre = np.array([v for t, v in vals if t < onset], dtype=float)
        post = [(t, v) for t, v in vals if t >= onset]
        if len(pre) < MIN_METRIC_SERIES or not post:
            continue
        n_series += 1
        shift, _ = _robust_shift(pre, np.array([v for _, v in post], dtype=float))
        max_shift = max(max_shift, shift)
        if shift > shift_by_entity.get(entity, 0.0):
            shift_by_entity[entity] = shift
            metric_by_entity[entity] = metric
        med = float(np.median(pre))
        mad = float(np.median(np.abs(pre - med)))
        scale = max(1.4826 * mad, abs(med) * 0.01, 1e-9)
        for t, v in post:
            if abs(v - med) > METRIC_STRONG_MAD * scale:
                if entity not in onset_by_entity or t < onset_by_entity[entity]:
                    onset_by_entity[entity] = t
                break
    return max_shift, n_series, shift_by_entity, onset_by_entity, metric_by_entity


def _onset_map(case, metric_onset: dict[str, dt.datetime]) -> dict[str, dt.datetime]:
    """Earliest post-onset anomaly timestamp per entity across metrics, logs, and traces."""
    onset = case.alert.alert_timestamp
    out = dict(metric_onset)
    pre_templates = defaultdict(set)
    for o in case.observations["logs"]:
        e = canonical_entity(o.entity_id)
        if e and o.timestamp < onset:
            pre_templates[e].add(log_template(o.text))
    # Only NOVEL post-onset templates count as log onset.
    log_onset: dict[str, dt.datetime] = {}
    for o in case.observations["logs"]:
        e = canonical_entity(o.entity_id)
        if e and o.timestamp >= onset and log_template(o.text) not in pre_templates[e]:
            if e not in log_onset or o.timestamp < log_onset[e]:
                log_onset[e] = o.timestamp
    for e, t in log_onset.items():
        if e not in out or t < out[e]:
            out[e] = t

    grouped = defaultdict(lambda: {"pre_d": [], "pre_e": [], "post": []})
    for o in case.observations["traces"]:
        e = canonical_entity(o.entity_id)
        if not e:
            continue
        p = o.payload
        d = float(p.get("duration", 0) or 0) / 1e6
        err = float(p.get("statusCode") == "2")
        if o.timestamp < onset:
            grouped[e]["pre_d"].append(d)
            grouped[e]["pre_e"].append(err)
        else:
            grouped[e]["post"].append((o.timestamp, d, err))
    for e, g in grouped.items():
        pre_d = np.asarray(g["pre_d"], dtype=float)
        pre_e = np.asarray(g["pre_e"], dtype=float)
        med_d = float(np.median(pre_d)) if len(pre_d) else 0.0
        mad_d = float(np.median(np.abs(pre_d - med_d))) if len(pre_d) else 0.0
        scale_d = max(1.4826 * mad_d, abs(med_d) * 0.01, 1e-9)
        base_err = float(np.median(pre_e)) if len(pre_e) else 0.0
        for t, d, err in sorted(g["post"]):
            if err > base_err or (len(pre_d) >= 3 and d > med_d + METRIC_STRONG_MAD * scale_d):
                if e not in out or t < out[e]:
                    out[e] = t
                break
    return out


def _propagation(case, entity: str, leaders: list[str], n_leaders: int) -> tuple[float, int | None]:
    graph = case.topology
    if not leaders or entity not in graph:
        return 0.0, None
    best, best_dist = 0.0, None
    for s in leaders[:n_leaders]:
        if s == entity:
            continue
        d = _directed_dist(graph, entity, s)
        if d >= 10**6:
            continue
        val = 1.0 / (1 + d)
        if val > best:
            best, best_dist = val, d
    return best, best_dist


def _explain(case, best: str, arm: str, p_metric: dict, metric_by_entity: dict, shift_by_entity: dict,
             first_onset: dict[str, dt.datetime], leaders: list[str], graph) -> tuple[str, list[str]]:
    """Compact deterministic evidence-cited explanation; no label vocabulary, no GT."""
    onset = case.alert.alert_timestamp
    metric = metric_by_entity.get(best, "")
    shift = shift_by_entity.get(best, 0.0)
    first = first_onset.get(best)
    prec = "before" if (first is not None and first <= onset) else "after"
    reason = (
        f"root cause {best}: {arm} evidence, metric {metric} robust shift {shift:.1f} MAD, "
        f"first anomaly {prec} alert, directed propagation among top symptoms"
    )
    steps: list[str] = []
    if metric:
        steps.append(f"metric {metric} on {best} shifts {shift:.1f} MAD against pre-onset baseline")
    # Novel log templates on the best entity or its family
    family = service_family(best)
    seen_templates = set()
    pre_templates = {log_template(o.text) for o in case.observations["logs"] if o.timestamp < onset}
    for o in case.observations["logs"]:
        e = canonical_entity(o.entity_id)
        if o.timestamp >= onset and (e == best or service_family(e) == family):
            tpl = log_template(o.text)
            if tpl and tpl not in pre_templates and tpl not in seen_templates:
                seen_templates.add(tpl)
                steps.append(f"novel log template on {e}: {tpl[:80]}")
                if len(steps) >= MAX_TRACE_STEPS:
                    break
    for o in case.observations["traces"]:
        e = canonical_entity(o.entity_id)
        if o.timestamp >= onset and (e == best or service_family(e) == family):
            p = o.payload
            if p.get("statusCode") == "2" or float(p.get("duration", 0) or 0) > 0:
                steps.append(f"trace on {e}: statusCode={p.get('statusCode')}, duration={float(p.get('duration', 0) or 0)/1e6:.1f}ms")
                break
    d, dist = _propagation(case, best, [s for s in leaders if s != best], 1)
    if dist is not None:
        steps.append(f"directed propagation from {best} reaches symptom leader in {dist} hop(s)")
    if first is not None:
        delta = (first - onset).total_seconds()
        steps.append(f"first anomaly onset {delta:+.1f}s relative to alert")
    return reason, steps[:MAX_TRACE_STEPS]


def predict(case) -> dict:
    """Return RGCE-v3 ranking, component, deterministic explanation, and diagnostics."""
    cand = build_candidates(case)
    channels = cand["channels"]
    inventory = cand["inventory"]
    p = {name: _percentiles(channels[name]) for name in ("metric", "log", "trace", "topology")}
    p_metric, p_log, p_trace, p_topology = (p[k] for k in ("metric", "log", "trace", "topology"))

    max_shift, n_series, shift_by_entity, metric_onset, metric_by_entity = _metric_diagnostics(case)
    gate = (max_shift >= METRIC_STRONG_MAD and n_series >= MIN_METRIC_SERIES)
    arm = "macr" if gate else "tdp"
    first_onset = _onset_map(case, metric_onset)
    onset = case.alert.alert_timestamp
    O = {e: 1.0 if (e in first_onset and first_onset[e] <= onset) else 0.0 for e in inventory}

    symptom_rank = sorted(
        ((max(p_metric.get(e, 0.0), p_log.get(e, 0.0), p_trace.get(e, 0.0)), e) for e in inventory),
        key=lambda x: (-x[0], x[1]),
    )
    symptom_leaders = [e for _, e in symptom_rank if _ > 0][:max(TOP_SYMPTOMS, TDP_LEADERS)]

    scores: dict[str, float] = {}
    prop_diag: dict[str, float] = {}
    if arm == "macr":
        metric_leaders = sorted(((p_metric.get(e, 0.0), e) for e in p_metric), key=lambda x: (-x[0], x[1]))[:POOL_SIZE]
        pool = {e for _, e in metric_leaders}
        fam_of = {e: service_family(e) for e in inventory}
        corroborated_families = {
            fam_of[e] for e in pool if p_log.get(e, 0.0) > 0 or p_trace.get(e, 0.0) > 0
        }
        for e in inventory:
            if fam_of[e] in corroborated_families and (p_log.get(e, 0.0) > 0 or p_trace.get(e, 0.0) > 0):
                pool.add(e)
        fam_support: dict[str, float] = {}
        for e in inventory:
            f = fam_of[e]
            val = max(p_log.get(e, 0.0), p_trace.get(e, 0.0))
            if val > fam_support.get(f, 0.0):
                fam_support[f] = val
        for e in pool:
            c, _ = _propagation(case, e, symptom_leaders, TOP_SYMPTOMS)
            prop_diag[e] = c
            scores[e] = (
                p_metric.get(e, 0.0) * (1.0 + ALPHA_PROP * c + BETA_ONSET * O[e])
                + GAMMA_FAMILY * fam_support.get(fam_of[e], 0.0)
            )
    else:
        for e in inventory:
            c, _ = _propagation(case, e, symptom_leaders, TDP_LEADERS)
            prop_diag[e] = c
            scores[e] = c + TDP_METRIC_MIX * p_metric.get(e, 0.0)

    ranked = sorted(
        inventory,
        key=lambda e: (-scores.get(e, 0.0), -p_metric.get(e, 0.0), -p_topology.get(e, 0.0), e),
    )
    ranking = [{"entity": e, "rank": i, "score": float(scores.get(e, 0.0))} for i, e in enumerate(ranked[:TOP_N], 1)]
    best = ranked[0]
    reason, steps = _explain(case, best, arm, p_metric, metric_by_entity, shift_by_entity,
                             first_onset, symptom_leaders, case.topology)
    return {
        "case_id": case.case_id,
        "component": best,
        "arm": arm,
        "ranking": ranking,
        "reason": reason,
        "reasoning_trace": [{"observation": s} for s in steps],
        "channels": channels,
        "inventory": inventory,
        "stats": {
            **cand["stats"],
            "max_metric_shift": float(max_shift),
            "n_metric_series": int(n_series),
            "gate": arm,
            "n_onset_entities": len(first_onset),
            "n_preceding_alert": int(sum(O.values())),
            "n_scored": len(scores),
            "top_propagation": float(prop_diag.get(best, 0.0)),
        },
    }
