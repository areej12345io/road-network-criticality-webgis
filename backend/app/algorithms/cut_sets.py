
import networkx as nx

from .graph_utils import count_components
from .short_cycles import find_short_cycle


def minimum_spanning_tree_edges(data):
    """Return original edge IDs belonging to a minimum spanning tree."""

    graph = nx.MultiGraph()
    graph.add_nodes_from(range(data.number_of_nodes))

    for edge_id, (u, v) in enumerate(zip(data.eu, data.ev)):
        u, v = int(u), int(v)

        if u == v:
            continue

        graph.add_edge(
            u,
            v,
            key=edge_id,
            weight=float(data.lengths[edge_id]),
            edge_id=edge_id,
        )

    if not nx.is_connected(graph):
        raise ValueError("The input network must be connected.")

    tree = nx.minimum_spanning_tree(
        graph,
        weight="weight",
        algorithm="kruskal",
    )

    return {
        attributes["edge_id"]
        for _, _, attributes in tree.edges(data=True)
    }


def find_candidate_cut_sets(
    data,
    spanning_tree_edges=None,
    max_links=2,
    max_components=2,
):
    """
    Generate candidate cut sets using recursive shortest-cycle detection.

    Supports cut sets producing up to max_components components.
    """

    if max_links < 1:
        raise ValueError("max_links must be at least 1.")

    if max_components < 2:
        raise ValueError("max_components must be at least 2.")

    if max_components > max_links + 1:
        raise ValueError(
        "max_components cannot exceed max_links + 1."
    )

    if count_components(data) != 1:
        raise ValueError("The input network must be connected.")

    if spanning_tree_edges is None:
        spanning_tree_edges = minimum_spanning_tree_edges(data)

    spanning_tree_edges = set(spanning_tree_edges)

    candidates = set()
    visited = set()

    def recurse(level, restricted_edges, link):
        restricted_edges = frozenset(restricted_edges | {link})

        state = (level, restricted_edges, link)

        if state in visited:
            return

        visited.add(state)

        if len(restricted_edges) > max_links:
            return

        cycle = find_short_cycle(
            data,
            link,
            restricted_edges,
        )

        if cycle is not None:
            if len(restricted_edges) < max_links:
                for edge_id in cycle:
                    recurse(
                        level,
                        restricted_edges,
                        edge_id,
                    )

            return

        candidates.add(restricted_edges)

        # Explore additional components when permitted.
        if (
            len(restricted_edges) < max_links
            and level + 1 < max_components
        ):
            for edge_id in sorted(spanning_tree_edges - restricted_edges):
                recurse(
                    level + 1,
                    restricted_edges,
                    edge_id,
                )

    for edge_id in sorted(spanning_tree_edges):
        recurse(1, frozenset(), edge_id)

    return candidates


def is_minimal_cut_set(
    data,
    cut_set,
    max_components=2,
):
    """
    Check whether a cut set is minimal.

    Removing the set must create between 2 and max_components
    components, and restoring any one removed edge must reduce
    the component count.
    """

    cut_set = frozenset(cut_set)

    if not cut_set:
        return False

    component_count = count_components(data, cut_set)

    if not 2 <= component_count <= max_components:
        return False

    for edge_id in cut_set:
        restored = cut_set - {edge_id}

        if count_components(data, restored) >= component_count:
            return False

    return True


def find_minimal_cut_sets(
    data,
    max_links=2,
    max_components=2,
    spanning_tree_edges=None,
):
    """Find minimal cut sets within the requested limits."""

    candidates = find_candidate_cut_sets(
        data,
        spanning_tree_edges=spanning_tree_edges,
        max_links=max_links,
        max_components=max_components,
    )

    return {
        candidate
        for candidate in candidates
        if is_minimal_cut_set(
            data,
            candidate,
            max_components=max_components,
        )
    }
