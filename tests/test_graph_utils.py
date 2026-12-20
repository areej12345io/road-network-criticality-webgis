
import networkx as nx

from backend.app.algorithms.graph_utils import (
    prepare_graph,
    find_bridges,
    count_components,
)


def test_four_node_path():
    graph = nx.MultiGraph()
    graph.add_edges_from([(0, 1), (1, 2), (2, 3)])

    data = prepare_graph(graph)

    assert data.number_of_nodes == 4
    assert data.number_of_edges == 3
    assert len(find_bridges(data)) == 3
    assert count_components(data) == 1

    print("PASS: Four-node path")


def test_cycle():
    graph = nx.MultiGraph()
    graph.add_edges_from([
        (0, 1), (1, 2), (2, 3), (3, 0)
    ])

    data = prepare_graph(graph)

    assert len(find_bridges(data)) == 0
    assert count_components(data, {0}) == 1

    print("PASS: Four-node cycle")


def test_parallel_roads():
    graph = nx.MultiGraph()
    graph.add_edge(0, 1, key=0)
    graph.add_edge(0, 1, key=1)
    graph.add_edge(1, 2, key=0)

    data = prepare_graph(graph)

    bridges = find_bridges(data)

    assert len(bridges) == 1
    assert count_components(data, {0}) == 1
    assert count_components(data, {2}) == 2

    print("PASS: Parallel roads")


def test_population():
    graph = nx.MultiGraph()
    graph.add_node(0, population=100)
    graph.add_node(1, population=200)
    graph.add_edge(0, 1)

    data = prepare_graph(graph)

    assert data.total_population == 300

    print("PASS: Population attributes")


if __name__ == "__main__":
    test_four_node_path()
    test_cycle()
    test_parallel_roads()
    test_population()

    print("\nALL GRAPH UTILITY TESTS PASSED")

def test_bridge_detection_with_reversed_edge_orientation():
    import networkx as nx

    from backend.app.algorithms.graph_utils import (
        prepare_graph,
        find_bridges,
    )

    graph = nx.MultiGraph()

    # Deliberately insert edges in different orientations.
    graph.add_edge(1, 2, length=10)
    graph.add_edge(3, 2, length=10)
    graph.add_edge(3, 4, length=10)

    data = prepare_graph(graph)

    bridges = find_bridges(data)

    assert len(bridges) == 3
