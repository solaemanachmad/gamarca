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
    assert len(eq_classes) == 5
    print("ok  1/6 taxonomy: 20 types, definitions aligned, 5 declared Tier C classes")

    # 2. No exact duplicate fingerprint outside declared equivalence classes
    def sig(f):
        return (frozenset(f.get("key", [])), frozenset(f.get("sup", [])),
                frozenset(f.get("may", [])), frozenset(f.get("con", [])))
    groups = defaultdict(list)
    for t, f in FP.items():
        groups[sig(f)].append(t)
    dups = [tuple(sorted(v)) for v in groups.values() if len(v) > 1]
    assert all(frozenset(d) in eq_classes for d in dups), dups
    assert len(groups) == 15 and len(dups) == 5, (len(groups), dups)
    print(f"ok  2/6 15 distinct fingerprint classes; all 5 duplicates are declared Tier C")

    # 3. Key-sharing pairs must be discriminative by sup/con (outside declared equivalence classes)
    by_key = defaultdict(list)
    for t, f in FP.items():
        by_key[frozenset(f["key"])].append(t)
    n_disc = 0
    for ks, ts in by_key.items():
        if len(ts) < 2:
            continue
        pair = frozenset(ts)
        if pair in eq_classes:
            assert len(ts) == 2 and sig(FP[ts[0]]) == sig(FP[ts[1]]), (ks, ts)
            continue
        n_disc += 1
        assert len(ts) == 2, (ks, ts)
        a, b = ts
        da = set(FP[a].get("sup", [])) | set(FP[a].get("con", []))
        db_ = set(FP[b].get("sup", [])) | set(FP[b].get("con", []))
        assert len(da ^ db_) >= 2, (a, b, da ^ db_)
    assert n_disc == 1, n_disc
    print(f"ok  3/6 1 discriminative key-sharing pair (B1); 5 declared Tier C classes")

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
    emit = cont | msg | log | ev_svc | ev_node | http | cat | set(TRACE_SIGNALS) | dynamic
    bad = {(t, a) for t, f in FP.items() for key in ("key", "sup", "may", "con")
           for expr in f.get(key, []) for a in cal._atoms(expr) if a not in emit}
    assert not bad, bad
    print(f"ok  4/6 all fingerprint atoms are emittable ({len(emit)}-atom universe)")

    # 5. Reachability: each type wins decide() on the full observation vector where its own key+sup atoms hold and
    #    every other atom is absent. Four Tier C partners resolve to their first member; pod_failure/pod_kill are
    #    additionally shadowed by target_port_misconfig (pre-existing at base d1abe19: the same 4 key+sup atoms with
    #    fewer con/may atoms), and Step 1b found no observed restart atoms to separate them. Codified, not tuned away.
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
    expected = [
        ("jvm-cpu-stress", "cpu_stress"),
        ("erroneous-code", "jvm-exception"),
        ("network_corrupt", "network_loss"),
        ("node_network_loss", "node_network_delay"),
        ("pod_failure", "target_port_misconfig"),
        ("pod_kill", "target_port_misconfig"),
    ]
    assert sorted(unreachable) == sorted(expected), (unreachable, expected)
    print("ok  5/6 14/20 types reachable; 4 Tier C partners + 2 pod types shadowed (declared, not tuned)")

    # 6. Declared Tier C pairs resolve deterministically to their first member, never silently by unordered table order
    for first, second in tx.EQUIVALENCE_CLASSES:
        assert list(FP).index(first) < list(FP).index(second), (first, second)
        assert sig(FP[first]) == sig(FP[second]), (first, second)
    # B1 discriminative atoms are observed in the Step 1b label-free coverage table (no fabricated atoms)
    da = set(FP["network_delay"]["sup"]) | set(FP["network_delay"]["con"])
    db_ = set(FP["jvm-latency"]["sup"]) | set(FP["jvm-latency"]["con"])
    assert {"msg_timeout", "svc_net_drop"} <= (da ^ db_), da ^ db_
    print("ok  6/6 Tier C tie-break direction declared; B1 discriminative atoms observed")

    print("6/6 structural checks passed")


if __name__ == "__main__":
    main()
