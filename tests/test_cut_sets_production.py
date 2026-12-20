from itertools import combinations

import networkx as nx

from backend.app.algorithms.graph_utils import prepare_graph
from backend.app.algorithms.cut_sets import (
    find_minimal_cut_sets,
    minimum_spanning_tree_edges,
    is_minimal_cut_set,
)


def brute_force_minimal_cut_sets(data, max_links=2):
    """Independent reference implementation for small test graphs."""

    results = set()

    for size in range(1, max_links + 1):
        for combination in combinations(range(data.number_of_edges), size):
            cut_set = frozenset(combination)

            if is_minimal_cut_set(data, cut_set):
                results.add(cut_set)

    return results


def compare_with_brute_force(graph, name):
    data = prepare_graph(graph)

    recursive = find_minimal_cut_sets(data, max_links=2)
    brute_force = brute_force_minimal_cut_sets(data, max_links=2)

    assert recursive == brute_force, (
        f"{name}: recursive and brute-force results differ.\n"
        f"Recursive: {recursive}\n"
        f"Brute force: {brute_force}"
    )


def test_four_node_cycle():
    compare_with_brute_force(nx.cycle_graph(4), "Four-node cycle")


def test_two_cycles_joined_by_bridge():
    graph = nx.Graph()
    graph.add_edges_from([
        (0, 1), (1, 2), (2, 3), (3, 0),
        (3, 4),
        (4, 5), (5, 6), (6, 7), (7, 4),
    ])
    compare_with_brute_force(graph, "Two cycles joined by bridge")


def test_square_with_diagonal():
    graph = nx.Graph()
    graph.add_edges_from([
        (0, 1), (1, 2), (2, 3), (3, 0),
        (0, 2),
    ])
    compare_with_brute_force(graph, "Square with diagonal")


def test_tree():
    compare_with_brute_force(nx.path_graph(5), "Tree")


def test_complete_graph():
    compare_with_brute_force(nx.complete_graph(4), "Complete graph K4")


def test_parallel_roads():
    graph = nx.MultiGraph()
    graph.add_nodes_from([0, 1])
    graph.add_edge(0, 1, length=10)
    graph.add_edge(0, 1, length=20)
    compare_with_brute_force(graph, "Two parallel roads")


def test_disconnected_graph_rejected():
    graph = nx.Graph()
    graph.add_edges_from([(0, 1), (2, 3)])
    data = prepare_graph(graph)

    try:
        minimum_spanning_tree_edges(data)
    except ValueError:
        pass
    else:
        raise AssertionError("Disconnected graph should be rejected.")
