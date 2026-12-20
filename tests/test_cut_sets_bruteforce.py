
from itertools import combinations

import networkx as nx
import pytest
import random
from backend.app.algorithms.graph_utils import (
    prepare_graph,
    count_components,
    find_bridges,
)
from backend.app.algorithms.cut_sets import find_minimal_cut_sets


def brute_force_minimal_cut_sets(
    data,
    max_links=2,
    max_components=2,
):
    """Exhaustively identify minimal cut sets."""

    results = set()
    edge_ids = range(data.number_of_edges)

    for size in range(1, max_links + 1):
        for candidate in combinations(edge_ids, size):
            candidate = frozenset(candidate)

            component_count = count_components(data, candidate)

            if not 2 <= component_count <= max_components:
                continue

            minimal = all(
                count_components(data, candidate - {edge_id})
                < component_count
                for edge_id in candidate
            )

            if minimal:
                results.add(candidate)

    return results

def make_graph(case):
    graph = nx.MultiGraph()

    if case == "cycle":
        graph.add_edges_from([
            (0, 1), (1, 2), (2, 3), (3, 0)
        ])

    elif case == "two_cycles_bridge":
        graph.add_edges_from([
            (0, 1), (1, 2), (2, 3), (3, 0),
            (3, 4),
            (4, 5), (5, 6), (6, 7), (7, 4),
        ])

    elif case == "square_diagonal":
        graph.add_edges_from([
            (0, 1), (1, 2), (2, 3), (3, 0),
            (0, 2),
        ])

    elif case == "tree":
        graph.add_edges_from([
            (0, 1), (1, 2), (2, 3), (3, 4)
        ])

    elif case == "complete":
        graph.add_edges_from(nx.complete_graph(4).edges())

    elif case == "parallel_roads":
        graph.add_edge(0, 1)
        graph.add_edge(0, 1)
        graph.add_edges_from([
            (1, 2), (2, 3), (3, 0)
        ])

    elif case == "two_parallel_connector_roads":
        graph.add_edges_from([
            (0, 1), (1, 2), (2, 3), (3, 0),
            (4, 5), (5, 6), (6, 7), (7, 4),
        ])
        graph.add_edge(3, 4)
        graph.add_edge(3, 4)

    return graph


@pytest.mark.parametrize(
    "case",
    [
        "cycle",
        "two_cycles_bridge",
        "square_diagonal",
        "tree",
        "complete",
        "parallel_roads",
        "two_parallel_connector_roads",
    ],
)
def test_recursive_cut_sets_match_brute_force(case):
    graph = make_graph(case)
    data = prepare_graph(graph)

    recursive_results = find_minimal_cut_sets(
        data,
        max_links=2,
    )

    brute_force_results = brute_force_minimal_cut_sets(
        data,
        max_links=2,
    )

    assert recursive_results == brute_force_results, (
        f"Mismatch for {case}.\n"
        f"Recursive only: {recursive_results - brute_force_results}\n"
        f"Brute force only: {brute_force_results - recursive_results}"
    )

    # Independently verify all one-road cut sets.
    recursive_bridges = {
        next(iter(cut))
        for cut in recursive_results
        if len(cut) == 1
    }

    assert recursive_bridges == find_bridges(data)

@pytest.mark.parametrize("seed", range(30))
def test_recursive_cut_sets_match_brute_force_random_graphs(seed):
    """
    Compare recursive results with exhaustive enumeration
    on 30 reproducible connected multigraphs.
    """

    rng = random.Random(seed)

    graph = nx.MultiGraph()

    number_of_nodes = 4 + (seed % 4)
    graph.add_nodes_from(range(number_of_nodes))

    # First create a connected spanning tree.
    for node in range(1, number_of_nodes):
        parent = rng.randrange(node)
        graph.add_edge(parent, node)

    # Add extra roads, including possible parallel roads.
    extra_edges = rng.randint(0, 3)

    for _ in range(extra_edges):
        u, v = rng.sample(range(number_of_nodes), 2)
        graph.add_edge(u, v)

    data = prepare_graph(graph)

    recursive_results = find_minimal_cut_sets(
        data,
        max_links=2,
    )

    brute_force_results = brute_force_minimal_cut_sets(
        data,
        max_links=2,
    )

    assert recursive_results == brute_force_results, (
        f"Mismatch for random graph seed {seed}.\n"
        f"Nodes: {number_of_nodes}\n"
        f"Edges: {data.number_of_edges}\n"
        f"Recursive only: {recursive_results - brute_force_results}\n"
        f"Brute force only: {brute_force_results - recursive_results}"
    )


def test_recursive_cut_sets_all_connected_graphs_up_to_five_nodes():
    """
    Exhaustively compare recursive and brute-force results
    for every connected simple graph with 4 or 5 nodes.
    """

    tested_graphs = 0

    for number_of_nodes in (4, 5):

        possible_edges = list(
            combinations(range(number_of_nodes), 2)
        )

        for mask in range(1 << len(possible_edges)):

            graph = nx.MultiGraph()
            graph.add_nodes_from(range(number_of_nodes))

            for edge_index, (u, v) in enumerate(possible_edges):
                if mask & (1 << edge_index):
                    graph.add_edge(u, v)

            if not nx.is_connected(graph):
                continue

            data = prepare_graph(graph)

            recursive_results = find_minimal_cut_sets(
                data,
                max_links=2,
            )

            brute_force_results = brute_force_minimal_cut_sets(
                data,
                max_links=2,
            )

            assert recursive_results == brute_force_results, (
                f"Mismatch for {number_of_nodes} nodes, mask={mask}\n"
                f"Recursive only: "
                f"{recursive_results - brute_force_results}\n"
                f"Brute force only: "
                f"{brute_force_results - recursive_results}"
            )

            tested_graphs += 1

    assert tested_graphs > 0

    print(f"\nExhaustively validated {tested_graphs} connected graphs.")
def test_three_component_cut_sets_match_brute_force():
    """
    Validate recursive cut-set detection when up to
    three components are permitted.
    """

    graph = make_graph("tree")
    data = prepare_graph(graph)

    recursive_results = find_minimal_cut_sets(
        data,
        max_links=2,
        max_components=3,
    )

    brute_force_results = brute_force_minimal_cut_sets(
        data,
        max_links=2,
        max_components=3,
    )

    assert recursive_results == brute_force_results, (
        f"Recursive only: {recursive_results - brute_force_results}\n"
        f"Brute force only: {brute_force_results - recursive_results}"
    )

    # Confirm that two-road cut sets create exactly three components.
    three_component_sets = {
        cut
        for cut in recursive_results
        if count_components(data, cut) == 3
    }

    assert len(three_component_sets) > 0

    print(
        f"\nValidated {len(three_component_sets)} "
        "minimal cut sets producing three components."
    )