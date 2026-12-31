"""Structural tests for RGCE-v3 (no ground truth, no GAMA inference)."""
from __future__ import annotations

import datetime as dt
from types import SimpleNamespace

import networkx as nx

from evidence_rca.model_v3 import predict

ONSET = dt.datetime(2026, 1, 1, tzinfo=dt.timezone.utc)


def obs(e, m, t, **p):
    return SimpleNamespace(entity_id=e, modality=m, timestamp=t, text=p.pop("text", ""), payload=p)


def make_case(strong_metric: bool):
    """db-2 is the upstream cause; web-1 is a downstream symptom."""
    g = nx.DiGraph()
    g.add_edge("db-2", "web-1")
    db_post = 1000.0 if strong_metric else 101.0
    web_post = 20.0 if strong_metric else 10.0
    metrics = []
    for i in range(-4, 4):
        t = ONSET + dt.timedelta(minutes=i)
        metrics.append(obs("db-2", "metrics", t, metric="latency", value=100 if i < 0 else db_post))
        metrics.append(obs("web-1", "metrics", t + dt.timedelta(minutes=2 if i >= 0 else 0),
                           metric="latency", value=10 if i < 0 else web_post))
        metrics.append(obs("cache-1", "metrics", t, metric="latency", value=5))
    logs = [obs("db-2", "logs", ONSET - dt.timedelta(seconds=10), text="normal healthy"),
            obs("db-2", "logs", ONSET + dt.timedelta(minutes=1), text="fatal lock timeout on node 42")]
    traces = [obs("web-1", "traces", ONSET + dt.timedelta(minutes=3), duration=900_000_000, statusCode="2")]
    return SimpleNamespace(case_id="synth-v3", alert=SimpleNamespace(alert_timestamp=ONSET),
                           topology=g, observations={"metrics": metrics, "logs": logs, "traces": traces})


def test_macr_ranks_upstream_cause_first():
    r = predict(make_case(strong_metric=True))
    assert r["arm"] == "macr"
    assert r["component"] == "db-2"
    assert len(r["ranking"]) == 3
    assert len(r["reasoning_trace"]) <= 5
    assert r["reason"]


def test_tdp_gate_and_directed_propagation():
    r = predict(make_case(strong_metric=False))
    assert r["arm"] == "tdp"
    assert r["component"] == "db-2"
    assert r["stats"]["top_propagation"] > 0


def test_determinism():
    a = predict(make_case(strong_metric=True))
    b = predict(make_case(strong_metric=True))
    assert [x["entity"] for x in a["ranking"]] == [x["entity"] for x in b["ranking"]]


def test_direct_distance_symmetry():
    from evidence_rca.model_v3 import _directed_dist
    g = nx.DiGraph()
    g.add_edge("a", "b")
    assert _directed_dist(g, "a", "b") == 1
    assert _directed_dist(g, "b", "a") == 10**6


def test_onset_precedence_only_novel_logs():
    from evidence_rca.model_v3 import _onset_map
    case = make_case(strong_metric=True)
    from evidence_rca.model_v3 import _metric_diagnostics
    _, _, _, metric_onset, _ = _metric_diagnostics(case)
    m = _onset_map(case, metric_onset)
    assert "db-2" in m and m["db-2"] <= ONSET
