"""Offline structural tests for the AIOps2025 V7 ontology refinement (docs/aiops2025_ontology_refinement_v7.md).

Label-free: no AIOps2025 data, no ground truth, no model score. Runs in a subprocess with
DATASET_PROFILE=aiops2025 and PYTHONHASHSEED=0 so it cannot contaminate other test modules.

    python tests/test_aiops2025_ontology.py
"""
import os
import sys

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), ".."))


def test_suite():
    import subprocess
    env = dict(os.environ, DATASET_PROFILE="aiops2025", PYTHONHASHSEED="0")
    subprocess.run([sys.executable, os.path.abspath(__file__)], check=True, env=env)


def main():
    from collections import defaultdict
    import math

    from pipeline.calibration import calibrated as cal
    from pipeline.calibration import fault as fa
    from pipeline.calibration import belief as bd
    from pipeline.calibration.fingerprint import _TEXT_FAMILIES
    from pipeline.trace.structure import SIGNALS as TRACE_SIGNALS
    from data.dataset_profile import PROFILE
    from data.aiops2025 import taxonomy as tx
    from gama.config import Modules
    from gama.core.belief import Model, infer, fingerprints as core_fingerprints
    from gama.core.decide import decide

    assert PROFILE == "aiops2025"
    FP, DEF, LEVEL = tx.FINGERPRINTS, tx.DEFINITIONS, tx.LEVEL
    eq_classes = {frozenset(c) for c in tx.EQUIVALENCE_CLASSES}

    # 1. Taxonomy completeness
    assert len(FP) == 20, len(FP)
    assert set(DEF) == set(FP)
    assert set(tx.DERIVED_NODE_SIGNALS) == {"node_prop_latency", "node_prop_error"}
    print("ok  1/6 taxonomy: 20 types, definitions aligned")

    # 2. No exact duplicate fingerprint outside declared equivalence classes
    def sig(f):
        return (frozenset(f.get("key", [])), frozenset(f.get("sup", [])),
                frozenset(f.get("may", [])), frozenset(f.get("con", [])))
    groups = defaultdict(list)
    for t, f in FP.items():
        groups[sig(f)].append(t)
    dups = [tuple(sorted(v)) for v in groups.values() if len(v) > 1]
    assert all(frozenset(d) in eq_classes for d in dups), dups
    assert len(groups) == 19 and len(dups) == 1, (len(groups), dups)
    print(f"ok  2/6 19 distinct fingerprint classes; sole duplicate {dups[0]} is declared Tier C")

    # 3. Key-sharing pairs must be discriminative by sup/con (outside declared equivalence classes)
    by_key = defaultdict(list)
    for t, f in FP.items():
        by_key[frozenset(f["key"])].append(t)
    for ks, ts in by_key.items():
        if len(ts) < 2:
            continue
        pair = frozenset(ts)
        if pair in eq_classes:
            continue
        assert len(ts) == 2, (ks, ts)
        a, b = ts
        da = set(FP[a].get("sup", [])) | set(FP[a].get("con", []))
        db_ = set(FP[b].get("sup", [])) | set(FP[b].get("con", []))
        assert len(da ^ db_) >= 2, (a, b, da ^ db_)
    print(f"ok  3/6 all {len(by_key)} key-sharing pairs discriminative except declared Tier C")

    # 4. Every atom is emittable by the frozen core (+ derived node signals, + M2 trace omsg_* family)
    text_fams = [f for f, _ in _TEXT_FAMILIES]
    msg = {f"msg_{f}" for f in ("npe", "ratelimit", "dns", "refused", "timeout", "redis", "oom", "gc", "thread", "queue", "lb",
                                "netpol", "sql", "cache")}
    log = {f"log_{f}_rise" for f in text_fams}
    ev_svc = {f"ev_{f}" for f in ("oom", "crashloop", "unhealthy", "unschedulable", "scale_down", "restart", "evicted")}
    ev_node = {"ev_node_notready", "ev_node_oom", "ev_evicted"}
    http = {"http429", "http403", "http503", "http5xx"}
    cat = {"error_spans", "svc_unavailable", "db_err", "redis_err", "queue_err"}
    cont = ({n for n, _, _ in cal.NODE_SIGNALS} | {n for n, _, _ in cal.SVC_SIGNALS}
            | {n for n, _, _ in fa.SVC_SIGNALS_ALL} | {n for n, _, _ in fa.OP_SIGNALS}
            | {"op_request_rise", "node_net_rise", "node_net_drop", "svc_net_rise", "svc_net_drop"})
    dynamic = {a for f in core_fingerprints(Modules.parse("core")).values()
               for key in ("key", "sup", "may", "con") for expr in f.get(key, []) for a in cal._atoms(expr)}
    emit = cont | msg | log | ev_svc | ev_node | http | cat | set(TRACE_SIGNALS) | set(tx.DERIVED_NODE_SIGNALS) | dynamic
    bad = {(t, a) for t, f in FP.items() for key in ("key", "sup", "may", "con")
           for expr in f.get(key, []) for a in cal._atoms(expr) if a not in emit}
    assert not bad, bad
    print(f"ok  4/6 all fingerprint atoms are emittable ({len(emit)}-atom universe)")

    # 5. Reachability: each type wins decide() on the full observation vector where its own key+sup atoms hold and
    #    every other atom is absent, except network_corrupt (declared Tier C partner of network_loss).
    m = Modules.parse("core")
    model = Model(m)
    all_atoms = sorted(emit)
    unreachable = []
    for t, f in FP.items():
        root = "n1" if LEVEL[t] == "node" else "s1"
        own = {a for key in ("key", "sup") for expr in f.get(key, []) for a in cal._atoms(expr)}
        obs = [{"entity": root, "signal": a, "holds": a in own,
                "kind": "cont" if a in cont or a.startswith("log_") else "cat", "ev": ""} for a in all_atoms]
        db = {"services": {"s1": {}}, "nodes": {"n1": {}}, "hosts": {}, "_cal": {}, "_load_explained": ()}
        H = model.testable(model.hypotheses(db), obs)
        bg = bd.background(obs, db)
        expl = bd.explainers(db, {})
        ll, nh, na = model.ll_parts(obs, H, bg, expl, db)
        logp = model.prior(H) + ll + nh * math.log(0.5) + na * math.log(0.5)
        b = {"H": H, "bg": bg, "expl": expl, "logp": logp, "pi": 0.5, "onsets": {}, "mm_beta": None, "mm_k": None}
        got = decide(model, obs, b, logp, [], db, m, force_entity=root)["type"]
        if got != t:
            unreachable.append((t, got))
    assert {t for t, _ in unreachable} == {"network_corrupt"}, unreachable
    assert unreachable[0][1] == "network_loss", unreachable
    print("ok  5/6 19/20 types reachable on full observation vectors; network_corrupt is the declared Tier C partner")

    # 6. Derived node signals (A1) aggregate hosted-service propagated symptoms label-free
    obs = [
        {"entity": "s1", "signal": "svc_latency_rise", "holds": True, "kind": "cont", "ev": ""},
        {"entity": "s2", "signal": "svc_latency_rise", "holds": True, "kind": "cont", "ev": ""},
        {"entity": "s3", "signal": "svc_error_rise", "holds": True, "kind": "cont", "ev": ""},
        {"entity": "s4", "signal": "msg_timeout", "holds": True, "kind": "cat", "ev": ""},
    ]
    db = {"services": {f"s{i}": {} for i in range(1, 5)}, "nodes": {"n1": {}, "n2": {}},
          "hosts": {"s1": ["n1"], "s2": ["n1"], "s3": ["n2"], "s4": ["n2"]}}
    d = {(o["entity"], o["signal"]): o["holds"] for o in tx.derived_node_observations(obs, db)}
    assert d[("n1", "node_prop_latency")] is True and d[("n1", "node_prop_error")] is False, d
    assert d[("n2", "node_prop_latency")] is False and d[("n2", "node_prop_error")] is True, d
    print("ok  6/6 derived node signals separate propagated latency from propagated errors")

    print("6/6 structural checks passed")


if __name__ == "__main__":
    main()
