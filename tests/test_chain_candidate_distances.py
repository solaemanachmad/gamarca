from gama.core.chain import candidate_topology_distances


def test_candidate_topology_distances_are_directed_and_diagnostic_only():
    rank = [
        {"entity": "root", "level": "service"},
        {"entity": "middle", "level": "service"},
        {"entity": "alert", "level": "service"},
        {"entity": "unrelated", "level": "service"},
        {"entity": "node", "level": "node"},
    ]
    callees = {"root": ["middle"], "middle": ["alert"]}
    hosts = {"root": ["node"]}
    got = candidate_topology_distances(rank, callees, hosts, "alert")
    assert got == {"root": 2, "middle": 1, "alert": 0, "unrelated": None, "node": 3}


def test_candidate_topology_distances_without_alert():
    rank = [{"entity": "root", "level": "service"}]
    assert candidate_topology_distances(rank, {"root": ["alert"]}, {}, None) == {"root": None}
