
import itertools
import networkx as nx


def brute_force_minimal_cut_sets(G, max_links, max_components):
    """Independent reference implementation using exhaustive enumeration."""
    edges = list(G.edges())
    results = set()

    for size in range(1, max_links + 1):
        for combination in itertools.combinations(edges, size):
            H = G.copy()
            H.remove_edges_from(combination)

            components = nx.number_connected_components(H)

            if not (2 <= components <= max_components):
                continue

            # Minimality: restoring any removed edge must reduce
            # the number of connected components.
            minimal = True

            for edge in combination:
                restored = H.copy()
                restored.add_edge(*edge)

                if nx.number_connected_components(restored) == components:
                    minimal = False
                    break

            if minimal:
                results.add(
                    frozenset(frozenset(edge) for edge in combination)
                )

    return results


def paper_style_cut_sets(G, max_links, max_components):
    """Reproduction of the recursive search structure in your Bonn script."""

    edges = list(G.edges())
    edge_ids = {frozenset(edge): i for i, edge in enumerate(edges)}

    indexed_edges = [
        (u, v, edge_ids[frozenset((u, v))])
        for u, v in edges
    ]

    adjacency = [[] for _ in range(G.number_of_nodes())]
    nodes = list(G.nodes())
    node_index = {node: i for i, node in enumerate(nodes)}

    for u, v, edge_id in indexed_edges:
        a, b = node_index[u], node_index[v]
        adjacency[a].append((b, edge_id))
        adjacency[b].append((a, edge_id))

    n = len(nodes)

    # Map each edge ID back to its original endpoints.
    endpoints = {
        edge_id: (node_index[u], node_index[v])
        for u, v, edge_id in indexed_edges
    }

    # Use Kruskal to create a spanning tree.
    T = nx.minimum_spanning_tree(G, algorithm="kruskal")
    spanning = {
        edge_ids[frozenset(edge)]
        for edge in T.edges()
    }

    def find_short_cycle(link, restricted):
        s, t = endpoints[link]

        queue = [s]
        parent = {s: None}

        for x in queue:
            if x == t:
                break

            for y, edge_id in adjacency[x]:
                if edge_id in restricted or y in parent:
                    continue

                parent[y] = (x, edge_id)
                queue.append(y)

        if t not in parent:
            return None

        path = []
        current = t

        while parent[current] is not None:
            previous, edge_id = parent[current]
            path.append(edge_id)
            current = previous

        path.reverse()
        return path

    candidates = set()

    def find_cut_sets(level, restricted_links, link):
        restricted_links = restricted_links | {link}
        found = set()

        cycle = find_short_cycle(link, restricted_links)

        if cycle is not None:
            if len(restricted_links) < max_links:
                for edge_id in cycle:
                    found |= find_cut_sets(
                        level, restricted_links, edge_id
                    )
        else:
            found.add(frozenset(restricted_links))

            if (
                len(restricted_links) < max_links
                and level + 1 < max_components
            ):
                for edge_id in spanning - restricted_links:
                    found |= find_cut_sets(
                        level + 1, restricted_links, edge_id
                    )

        return found

    for link in sorted(spanning):
        candidates |= find_cut_sets(1, frozenset(), link)

    def is_minimal(cut_set):
        H = G.copy()

        removed_edges = [
            edges[edge_id] for edge_id in cut_set
        ]
        H.remove_edges_from(removed_edges)

        components = nx.number_connected_components(H)

        if not (2 <= components <= max_components):
            return False

        for edge_id in cut_set:
            restored = H.copy()
            restored.add_edge(*edges[edge_id])

            if nx.number_connected_components(restored) == components:
                return False

        return True

    return {
        frozenset(
            frozenset(edges[edge_id]) for edge_id in cut_set
        )
        for cut_set in candidates
        if is_minimal(cut_set)
    }


def compare_network(name, G, max_links, max_components):
    expected = brute_force_minimal_cut_sets(
        G, max_links, max_components
    )

    actual = paper_style_cut_sets(
        G, max_links, max_components
    )

    print(f"\n{name}")
    print(f"Brute-force results: {len(expected)}")
    print(f"Recursive results:   {len(actual)}")

    missing = expected - actual
    extra = actual - expected

    if missing:
        print("Missing cut sets:", len(missing))

    if extra:
        print("Unexpected cut sets:", len(extra))

    assert actual == expected, (
        f"{name}: recursive results differ from brute force"
    )

    print("PASS")


def main():
    print("\nROADRESILIENCE AI")
    print("RECURSIVE CUT-SET VALIDATION")
    print("--------------------------------")

    # Network 1: simple cycle
    G1 = nx.cycle_graph(4)
    compare_network("Four-node cycle", G1, 3, 3)

    # Network 2: two cycles connected by a bridge
    G2 = nx.Graph()
    G2.add_edges_from(nx.cycle_graph(3).edges())
    G2.add_edges_from([
        (2, 3),
        (3, 4),
        (4, 5),
        (5, 3),
    ])
    compare_network("Two cycles joined by a bridge", G2, 3, 3)

    # Network 3: square with a diagonal
    G3 = nx.cycle_graph(4)
    G3.add_edge(0, 2)
    compare_network("Square with diagonal", G3, 3, 3)

    # Network 4: small tree
    G4 = nx.Graph()
    G4.add_edges_from([
        (0, 1),
        (1, 2),
        (1, 3),
        (3, 4),
    ])
    compare_network("Small tree", G4, 3, 3)

    # Network 5: complete graph with four nodes
    G5 = nx.complete_graph(4)
    compare_network("Complete graph K4", G5, 3, 3)

    print("\nALL RECURSIVE CUT-SET TESTS PASSED")


if __name__ == "__main__":
    main()
