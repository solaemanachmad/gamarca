"""Core v2 hierarchy normalization (label-free).

The frozen AIOps2025 loader already encodes service/pod/node relations in the topology and in
``memberships``.  This module only reads those explicit attributes.  It does not use a numeric suffix
alone to decide that a name is a pod: a node whose name ends in ``-03`` stays a node.  No AIOps2025
label is consulted.
"""
from __future__ import annotations

import re
from typing import Any, Dict, Iterable, Optional

_POD_SUFFIX = re.compile(r"^(?P<service>.+)-(?P<index>\d+)$")


def _attr(node: Any, name: str) -> str:
    try:
        return str(node.attributes.get(name, ""))
    except AttributeError:
        return ""


def _node_level(name: str, data: Dict[str, Any]) -> str:
    ent = data.get("entity")
    etype = str(getattr(ent, "entity_type", "")) if ent is not None else ""
    kind = _attr(ent, "kind")
    if etype == "k8s.node" or kind == "node":
        return "node"
    if etype == "k8s.pod" or kind == "pod":
        return "pod"
    if etype in ("apm.service", "apm.svc", "tidb"):
        return "service"
    if name.startswith("aiops-k8s-"):
        return "node"
    return "service"


def hierarchy_from_case(case: Any) -> Dict[str, Any]:
    """Return an explicit hierarchy map for a canonical AIOpsCase.

    The map has one entry per topology node: ``level``, ``parent`` (service for a pod), and ``host``
    (node hosting a pod).  ``services``, ``pods`` and ``nodes`` are exact sets taken from the topology.
    """
    topo = getattr(case, "topology", None)
    hierarchy: Dict[str, Dict[str, Optional[str]]] = {}
    services, pods, nodes = set(), set(), set()
    if topo is not None:
        for name, data in topo.nodes(data=True):
            name = str(name)
            level = _node_level(name, data)
            hierarchy[name] = {"level": level, "parent": None, "host": None}
            {"service": services, "pod": pods, "node": nodes}[level].add(name)
        for u, v, data in topo.edges(data=True):
            rel = ""
            try:
                rel = str(data.get("relation").relation_type)
            except AttributeError:
                rel = str(data.get("relation", ""))
            u, v = str(u), str(v)
            if rel == "contains" and u in nodes and v in hierarchy:
                hierarchy[v]["host"] = u
            elif rel == "calls" and u in services and v in pods:
                hierarchy[v]["parent"] = u
    memberships = getattr(case, "memberships", {}) or {}
    for pod, service in memberships.items():
        pod, service = str(pod), str(service)
        if pod in hierarchy:
            if hierarchy[pod]["level"] == "service":
                hierarchy[pod]["level"] = "pod"
                services.discard(pod)
                pods.add(pod)
            hierarchy[pod]["parent"] = service
            services.add(service)
            hierarchy.setdefault(service, {"level": "service", "parent": None, "host": None})
    for name in hierarchy:
        if hierarchy[name]["parent"] is None:
            m = _POD_SUFFIX.match(name)
            if m and name in pods and m.group("service") in services:
                hierarchy[name]["parent"] = m.group("service")
    return {"entities": hierarchy, "services": sorted(services), "pods": sorted(pods),
            "nodes": sorted(nodes), "memberships": {str(k): str(v) for k, v in memberships.items()}}


def normalize_entity(name: str, hierarchy: Dict[str, Any]) -> str:
    """Resolve an answer entity to an exact topology name; never invent a new entity."""
    if not name:
        return ""
    if name in hierarchy["entities"]:
        return name
    folded = {k.lower(): k for k in hierarchy["entities"]}
    return folded.get(str(name).lower(), name)


def describe_entity(name: str, hierarchy: Dict[str, Any]) -> Dict[str, Optional[str]]:
    name = normalize_entity(name, hierarchy)
    info = hierarchy["entities"].get(name, {"level": "unknown", "parent": None, "host": None})
    return {"entity": name, "level": info["level"], "parent": info["parent"], "host": info["host"]}


def taxonomy_level(fault_type: str) -> str:
    """A node-level fault type is identified by its fixed prefix; everything else is service-level.

    This matches ``data/aiops2025/taxonomy.py`` and remains valid if the profile is not active.
    """
    return "node" if str(fault_type).startswith("node_") else "service"


def hierarchy_consistent(entity: str, fault_type: str, hierarchy: Dict[str, Any]) -> bool:
    ent = describe_entity(entity, hierarchy)
    return ent["level"] in ("service", "pod") if taxonomy_level(fault_type) == "service" else ent["level"] == "node"
