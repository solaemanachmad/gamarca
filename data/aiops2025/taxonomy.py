"""AIOps2025 fault taxonomy as fingerprints (PREREGISTRATION_AIOPS2025.md A5). Active only with DATASET_PROFILE=aiops2025.

Written from the published type definitions (Cai et al. 2026, Table 2; the release README's injection list) and the Chaos-Mesh
documentation, over the signal vocabulary of the frozen core (pipeline/fault_calibrated.py) plus one family, `net` (network bytes /
packets), used only by this profile. Roles as on RCA100: key (one must hold; "a&b" both), sup (support), may (possible consequence,
absence uninformative), con (contradiction). Written without AIOps2025 labels; fault-type counts are not used (uniform priors).

Deviations from the A5 table, all forced by the frozen vocabulary (no signal 'msg_error' exists in the core: the log family 'error' is
not an observation of entity_signals): jvm-exception, erroneous-code and io-fault drop 'msg_error'.

V7 ontology refinement (docs/aiops2025_coverage_audit.md, docs/aiops2025_ontology_refinement_v7.md; label-free, before scoring):
five of the six key-sharing pairs are separated with stated A5/Chaos-Mesh evidence (Tier A + B), and `network_loss` / `network_corrupt`
remain an explicit equivalence class (Tier C, deterministic order tie-break) because the telemetry does not distinguish them. `phrase()`
is unchanged. No RCA100 profile code is affected.
"""
from collections import defaultdict

LEVEL = defaultdict(lambda: "service", {"node_cpu": "node", "node_memory": "node", "node_disk": "node",
                                        "node_network_delay": "node", "node_network_loss": "node"})
RESIDUAL = ()                                    # no fallback type in this taxonomy: uniform priors per entity
FALLBACK = {"node": "node_cpu", "service": "erroneous-code"}   # entity decided but no typed hypothesis testable (decide._fallback_type)

FINGERPRINTS = {
    # resource stress (StressChaos / JVMChaos)
    "cpu_stress":            dict(key=["svc_cpu_rise"], sup=["svc_latency_rise"], con=["svc_request_rise"]),
    "memory_stress":         dict(key=["svc_mem_rise"], sup=["svc_latency_rise"], con=[]),
    "jvm-cpu-stress":        dict(key=["svc_cpu_rise"], sup=["svc_latency_rise", "msg_gc", "log_gc_rise", "svc_gc_rise"],
                                  con=["svc_request_rise"]),
    "jvm-gc":                dict(key=["msg_gc", "svc_gc_rise"], sup=["svc_latency_rise", "svc_cpu_rise"], con=[]),
    "jvm-latency":           dict(key=["svc_latency_rise"], sup=["trace_slow_origin"], con=["svc_cpu_rise"]),
    "jvm-exception":         dict(key=["svc_error_rise", "http5xx"],
                                  sup=["error_spans", "trace_err_origin", "msg_npe", "log_npe_rise", "log_error_rise"], con=[]),
    # pod lifecycle (PodChaos)
    "pod_failure":           dict(key=["svc_request_drop", "msg_refused"],
                                  sup=["trace_err_origin", "http503", "svc_net_drop"], may=["svc_net_drop"],
                                  con=["svc_cpu_rise", "svc_restart_rise", "ev_restart"]),
    "pod_kill":              dict(key=["svc_request_drop", "msg_refused"],
                                  sup=["trace_err_origin", "svc_restart_rise", "ev_restart"], con=[]),
    # network (NetworkChaos / DNSChaos / misconfiguration)
    "network_delay":         dict(key=["svc_latency_rise"],
                                  sup=["trace_slow_origin", "msg_timeout", "log_timeout_rise", "svc_net_drop"], con=["svc_cpu_rise"]),
    "network_loss":          dict(key=["msg_timeout", "svc_error_rise"], sup=["trace_err_origin", "svc_latency_rise"], con=["svc_cpu_rise"]),
    "network_corrupt":       dict(key=["svc_error_rise", "msg_timeout"], sup=["trace_err_origin", "svc_latency_rise"], con=["svc_cpu_rise"]),
    "dns-error":             dict(key=["msg_dns"], sup=["svc_error_rise", "trace_err_origin"], con=[]),
    "target_port_misconfig": dict(key=["msg_refused", "trace_err_origin"], sup=["svc_request_drop", "http503"], con=[]),
    # code / IO (HTTPChaos, JVMChaos, IOChaos)
    "erroneous-code":        dict(key=["svc_error_rise", "http5xx"], sup=["error_spans", "trace_err_origin", "http5xx"], con=[]),
    "io-fault":              dict(key=["svc_disk_rise"], sup=["svc_latency_rise"], con=[]),
    # node level
    "node_cpu":              dict(key=["node_cpu_rise"], sup=[], con=[]),
    "node_memory":           dict(key=["node_mem_rise"], sup=[], con=[]),
    "node_disk":             dict(key=["node_disk_rise"], sup=[], con=[]),
    "node_network_delay":    dict(key=["node_net_drop", "node_net_rise"], sup=["node_prop_latency"], con=["node_cpu_rise"]),
    "node_network_loss":     dict(key=["node_net_drop", "node_net_rise"], sup=["node_prop_error"], con=["node_cpu_rise"]),
}

# Tier C equivalence class: declared, not silently resolved by table order (docs/aiops2025_ontology_refinement_v7.md).
EQUIVALENCE_CLASSES = (("network_loss", "network_corrupt"),)

# A1 derived node signals: propagated hosted-service symptoms, computed label-free from the case's observations and topology.
DERIVED_MIN_HOSTED = 2
DERIVED_NODE_SIGNALS = ("node_prop_latency", "node_prop_error")


def derived_node_observations(obs, db) -> list:
    """Node-level observations aggregating propagated symptoms of hosted services (A5 / V7 Tier A).

    A node's own `sup` roles can only read signals emitted at that node, so A5's prose support
    ("latency / errors of hosted services") is materialised here as two categorical node signals.
    Label-free: reads only observations and `db["hosts"]` (service -> hosting nodes).
    """
    hosted = defaultdict(list)
    for s, ns in (db.get("hosts") or {}).items():
        for n in ns:
            hosted[n].append(s)
    hold = {(o["entity"], o["signal"]) for o in obs if o.get("holds")}
    out = []
    for n in db.get("nodes", ()):
        svcs = sorted(hosted.get(n, ()))
        lat = [s for s in svcs if (s, "svc_latency_rise") in hold]
        err = [s for s in svcs if (s, "svc_error_rise") in hold or (s, "msg_timeout") in hold]
        out.append({"entity": n, "signal": "node_prop_latency", "holds": len(lat) >= DERIVED_MIN_HOSTED,
                    "kind": "cat", "ev": f"{len(lat)}/{len(svcs)} hosted services with svc_latency_rise (min {DERIVED_MIN_HOSTED})"})
        out.append({"entity": n, "signal": "node_prop_error", "holds": len(err) >= DERIVED_MIN_HOSTED,
                    "kind": "cat", "ev": f"{len(err)}/{len(svcs)} hosted services with svc_error_rise/msg_timeout "
                                        f"(min {DERIVED_MIN_HOSTED})"})
    return out

# One-line definitions shown to the LLM roles (typing shortlist, narrator, evidence-only reference arm), written like the RCA100 ones
# (data/taxonomy.py FAULT_DEFINITIONS): from the type names and the Chaos-Mesh fault kinds only, not from any AIOps2025 case or label.
DEFINITIONS = {
    "cpu_stress": "A stress process pins the CPU of a service's pod (StressChaos), slowing its request handling.",
    "memory_stress": "A stress process allocates memory in a service's pod (StressChaos), raising its memory use towards the limit.",
    "jvm-cpu-stress": "CPU stress injected inside the JVM of a Java service (JVMChaos), raising its CPU use and latency.",
    "jvm-gc": "Garbage collection is triggered repeatedly inside the JVM of a Java service (JVMChaos), stalling requests.",
    "jvm-latency": "Latency injected into a method of a Java service (JVMChaos): its calls become slow without a resource rise.",
    "jvm-exception": "A method of a Java service throws an injected exception (JVMChaos), so its requests fail with errors.",
    "pod_failure": "A service's pod is made unavailable for a period (PodChaos pod-failure): requests to it are refused or drop.",
    "pod_kill": "A service's pod is killed and restarted (PodChaos pod-kill): a short outage followed by a restart.",
    "network_delay": "Added latency on a service's network (NetworkChaos delay): its calls and responses become slow.",
    "network_loss": "Packet loss on a service's network (NetworkChaos loss): timeouts, retries and errors on its calls.",
    "network_corrupt": "Packet corruption on a service's network (NetworkChaos corrupt): failed or retried calls and errors.",
    "dns-error": "DNS resolution fails for a service (DNSChaos): it cannot resolve the names of its dependencies.",
    "target_port_misconfig": "A Service's target port is misconfigured: connections to the service are refused although its pods run.",
    "erroneous-code": "Faulty application code (or injected HTTP faults) makes a service return errors, e.g. HTTP 5xx.",
    "io-fault": "Disk I/O of a service's pod is delayed or fails (IOChaos), slowing reads and writes.",
    "node_cpu": "CPU stress on a host node: all pods on the node compete for CPU.",
    "node_memory": "Memory stress on a host node: the node's memory is exhausted for the pods on it.",
    "node_disk": "Disk stress on a host node: high disk I/O on the node slows the pods on it.",
    "node_network_delay": "Added network latency on a host node: traffic of all pods on the node is slowed.",
    "node_network_loss": "Packet loss on a host node: traffic of all pods on the node suffers timeouts and errors.",
}
assert set(DEFINITIONS) == set(FINGERPRINTS)

# the `net` family: signals of this profile only (appended to fault_calibrated.NODE_SIGNALS / SVC_SIGNALS at import)
NODE_EXTRA = [("node_net_rise", ("net",), "up"), ("node_net_drop", ("net",), "down")]
SVC_EXTRA = [("svc_net_rise", ("net",), "up"), ("svc_net_drop", ("net",), "down")]


def phrase(t: str) -> str:
    """The taxonomy phrase written first in the answer's reason (Type Accuracy is keyword-matched): 'jvm-cpu-stress' -> 'jvm cpu stress'."""
    return t.replace("_", " ").replace("-", " ")
