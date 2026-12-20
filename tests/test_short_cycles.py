
import networkx as nx

from backend.app.algorithms.graph_utils import prepare_graph
from backend.app.algorithms.short_cycles import find_short_cycle


def test_four_node_cycle():
    graph = nx.MultiGraph()
    graph.add_edges_from([
        (0, 1), (1, 2), (2, 3), (3, 0)
    ])

    data = prepare_graph(graph)

    path = find_short_cycle(data, 0)

    assert path is not None
    assert len(path) == 3

    print("PASS: Four-node cycle")


def test_shortest_alternative_path():
    graph = nx.MultiGraph()

    # Direct alternative path: 0 -> 1 -> 3
    graph.add_edges_from([
        (0, 1), (1, 3),
        # Longer alternative path: 0 -> 2 -> 4 -> 3
        (0, 2), (2, 4), (4, 3),
        # Original road
        (0, 3)
    ])

    data = prepare_graph(graph)

    original_edge = next(
        i for i, edge in enumerate(data.edges)
        if edge[0] == 0 and edge[1] == 3
    )

    path = find_short_cycle(data, original_edge)

    assert path is not None
    assert len(path) == 2

    print("PASS: Shortest alternative path")


def test_no_alternative_path():
    graph = nx.MultiGraph()
    graph.add_edge(0, 1)
    graph.add_edge(1, 2)

    data = prepare_graph(graph)

    path = find_short_cycle(data, 0)

    assert path is None

    print("PASS: No alternative path")


def test_parallel_roads():
    graph = nx.MultiGraph()
    graph.add_edge(0, 1)
    graph.add_edge(0, 1)

    data = prepare_graph(graph)

    path = find_short_cycle(data, 0)

    assert path is not None
    assert len(path) == 1
    assert path[0] != 0

    print("PASS: Parallel roads")


def test_restricted_edges():
    graph = nx.MultiGraph()
    graph.add_edges_from([
        (0, 1), (1, 2), (2, 3), (3, 0)
    ])

    data = prepare_graph(graph)

    path = find_short_cycle(data, 0, restricted_edges={1})

    assert path is None

    print("PASS: Restricted edges")


if __name__ == "__main__":
    test_four_node_cycle()
    test_shortest_alternative_path()
    test_no_alternative_path()
    test_parallel_roads()
    test_restricted_edges()

    print("\nALL SHORT-CYCLE TESTS PASSED")
