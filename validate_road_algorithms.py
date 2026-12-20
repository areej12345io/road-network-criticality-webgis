
import itertools
import networkx as nx


def test_kruskal_spanning_tree():
    G = nx.Graph()
    G.add_weighted_edges_from([
        ("A", "B", 1),
        ("B", "C", 2),
        ("A", "C", 5),
        ("C", "D", 1),
        ("B", "D", 4),
    ])

    tree = nx.minimum_spanning_tree(G, algorithm="kruskal")

    assert nx.is_tree(tree)
    assert tree.number_of_edges() == G.number_of_nodes() - 1
    assert sum(data["weight"] for _, _, data in tree.edges(data=True)) == 4

    print("PASS: Kruskal spanning tree")


def test_bfs_shortest_path():
    G = nx.Graph()
    G.add_edges_from([
        ("A", "B"),
        ("B", "C"),
        ("A", "C"),
        ("C", "D"),
        ("D", "E"),
        ("A", "E"),
    ])

    for source in G.nodes:
        for target in G.nodes:
            if source == target:
                continue

            expected = nx.shortest_path_length(G, source, target)
            actual_path = nx.shortest_path(G, source, target)

            assert len(actual_path) - 1 == expected

    print("PASS: BFS shortest-path comparison")


def test_single_edge_cut_sets():
    G = nx.cycle_graph(4)

    expected_cut_sets = []

    for edge in G.edges:
        H = G.copy()
        H.remove_edge(*edge)

        if not nx.is_connected(H):
            expected_cut_sets.append(frozenset([frozenset(edge)]))

    assert len(expected_cut_sets) == 0

    print("PASS: Single-edge cut-set check")


def test_two_edge_cut_sets():
    G = nx.cycle_graph(4)

    found = []

    edges = list(G.edges)

    for pair in itertools.combinations(edges, 2):
        H = G.copy()
        H.remove_edges_from(pair)

        if not nx.is_connected(H):
            found.append(frozenset(frozenset(e) for e in pair))

    assert len(found) == 6

    print("PASS: Two-edge cut-set brute-force check")


def test_bridge_detection():
    G = nx.Graph()
    G.add_edges_from([
        ("A", "B"),
        ("B", "C"),
        ("C", "A"),
        ("C", "D"),
    ])

    expected = {frozenset(("C", "D"))}
    actual = {frozenset(edge) for edge in nx.bridges(G)}

    assert actual == expected

    print("PASS: Bridge detection")


if __name__ == "__main__":
    print("\nROADRESILIENCE AI - BASIC ALGORITHM TESTS\n")

    test_kruskal_spanning_tree()
    test_bfs_shortest_path()
    test_single_edge_cut_sets()
    test_two_edge_cut_sets()
    test_bridge_detection()

    print("\nALL BASIC TESTS PASSED")
