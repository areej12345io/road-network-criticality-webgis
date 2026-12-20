
from collections import Counter
from dataclasses import dataclass

import networkx as nx
import numpy as np


@dataclass
class GraphData:
    """Indexed representation of an undirected road network."""

    nodes: list
    edges: list
    node_index: dict
    edge_index: dict
    eu: np.ndarray
    ev: np.ndarray
    lengths: np.ndarray
    adjacency: list
    population: np.ndarray
    total_population: float

    @property
    def number_of_nodes(self):
        return len(self.nodes)

    @property
    def number_of_edges(self):
        return len(self.edges)


def prepare_graph(graph):
    """
    Convert an undirected NetworkX graph into indexed arrays.

    Parallel roads are retained as separate edges.
    Self-loops are retained in the edge list but excluded from adjacency.
    """

    if graph.is_directed():
        raise ValueError("Expected an undirected graph.")

    if graph.number_of_nodes() == 0:
        raise ValueError("The graph is empty.")

    nodes = list(graph.nodes)
    node_index = {node: i for i, node in enumerate(nodes)}

    if graph.is_multigraph():
        edges = list(graph.edges(keys=True, data=True))
    else:
        edges = [
            (u, v, 0, data)
            for u, v, data in graph.edges(data=True)
        ]

    eu = np.array(
        [node_index[u] for u, v, key, data in edges],
        dtype=np.int64
    )

    ev = np.array(
        [node_index[v] for u, v, key, data in edges],
        dtype=np.int64
    )

    lengths = np.array(
        [float(data.get("length", 0.0)) for u, v, key, data in edges],
        dtype=float
    )

    edge_index = {
        (min(u, v), max(u, v), key): i
        for i, (u, v, key, data) in enumerate(edges)
    }

    adjacency = [[] for _ in nodes]

    for edge_id, (u, v) in enumerate(zip(eu, ev)):
        if u == v:
            continue

        adjacency[u].append((v, edge_id))
        adjacency[v].append((u, edge_id))

    raw_population = [
        graph.nodes[node].get("population")
        for node in nodes
    ]

    population = np.zeros(len(nodes), dtype=float)

    for i, value in enumerate(raw_population):
        try:
            number = float(value)
            if np.isfinite(number) and number >= 0:
                population[i] = number
        except (TypeError, ValueError):
            pass

    return GraphData(
        nodes=nodes,
        edges=edges,
        node_index=node_index,
        edge_index=edge_index,
        eu=eu,
        ev=ev,
        lengths=lengths,
        adjacency=adjacency,
        population=population,
        total_population=float(population.sum())
    )



def find_bridges(data):
    """
    Detect bridges while correctly handling parallel roads.

    Returns original edge IDs, not node pairs.
    """

    simple_graph = nx.Graph()
    multiplicity = Counter()

    for u, v in zip(data.eu, data.ev):
        u = int(u)
        v = int(v)

        if u == v:
            continue

        pair = (min(u, v), max(u, v))
        multiplicity[pair] += 1
        simple_graph.add_edge(*pair)

    # Map each unique physical edge pair to its original edge ID.
    single_edges = {}

    for edge_id, (u, v) in enumerate(zip(data.eu, data.ev)):
        u = int(u)
        v = int(v)

        if u == v:
            continue

        pair = (min(u, v), max(u, v))

        if multiplicity[pair] == 1:
            single_edges[pair] = edge_id

    # Normalize NetworkX bridge orientation before dictionary lookup.
    bridge_edge_ids = set()

    for u, v in nx.bridges(simple_graph):
        pair = (min(int(u), int(v)), max(int(u), int(v)))

        if pair in single_edges:
            bridge_edge_ids.add(single_edges[pair])

    return bridge_edge_ids




def count_components(data, removed_edges=()):
    """
    Efficiently count connected components using Disjoint Set Union.

    Parallel edges are treated independently.
    Self-loops do not affect connectivity.
    """

    n = data.number_of_nodes

    parent = list(range(n))
    rank = [0] * n

    def find(x):
        while parent[x] != x:
            parent[x] = parent[parent[x]]
            x = parent[x]
        return x

    def union(a, b):
        root_a = find(a)
        root_b = find(b)

        if root_a == root_b:
            return

        if rank[root_a] < rank[root_b]:
            root_a, root_b = root_b, root_a

        parent[root_b] = root_a

        if rank[root_a] == rank[root_b]:
            rank[root_a] += 1

    removed = set(removed_edges)

    for edge_id, (u, v) in enumerate(zip(data.eu, data.ev)):
        if edge_id in removed:
            continue

        u = int(u)
        v = int(v)

        if u == v:
            continue

        union(u, v)

    return len({find(i) for i in range(n)})
