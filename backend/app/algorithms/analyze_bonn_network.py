import csv
import pickle
from pathlib import Path

from .graph_utils import prepare_graph, find_bridges
from .cut_sets import minimum_spanning_tree_edges

ROOT = Path(__file__).resolve().parents[3]
INPUT_FILE = ROOT / "data" / "bonn_streets_undirected.pkl"
OUTPUT_DIR = ROOT / "data" / "algorithm_baseline"

print("=" * 65)
print("BONN ROAD NETWORK: BASELINE ALGORITHM ANALYSIS")
print("=" * 65)

with open(INPUT_FILE, "rb") as file:
    graph = pickle.load(file)

data = prepare_graph(graph)

print("\nNETWORK")
print("Nodes:", data.number_of_nodes)
print("Edges:", data.number_of_edges)
print("Population:", data.total_population)

print("\n1. MINIMUM SPANNING TREE")
mst_edges = minimum_spanning_tree_edges(data)

mst_length = sum(data.lengths[i] for i in mst_edges)
network_length = sum(data.lengths)

print("MST edges:", len(mst_edges))
print("Expected MST edges:", data.number_of_nodes - 1)
print("MST total length (m):", round(mst_length, 2))
print("Total network length (m):", round(network_length, 2))
print("Non-MST edges:", data.number_of_edges - len(mst_edges))

assert len(mst_edges) == data.number_of_nodes - 1

print("\n2. BRIDGE IDENTIFICATION")
bridge_edges = find_bridges(data)

print("Bridge roads:", len(bridge_edges))
print("Non-bridge roads:", data.number_of_edges - len(bridge_edges))

OUTPUT_DIR.mkdir(parents=True, exist_ok=True)

def export_edges(edge_ids, filename):
    output_file = OUTPUT_DIR / filename

    with open(output_file, "w", newline="", encoding="utf-8") as file:
        writer = csv.DictWriter(
            file,
            fieldnames=[
                "edge_id",
                "u",
                "v",
                "key",
                "length_m",
                "highway",
                "bridge",
                "oneway",
                "population_u",
                "population_v",
            ],
        )
        writer.writeheader()

        for edge_id in sorted(edge_ids):
            u, v, key, attributes = data.edges[edge_id]

            writer.writerow({
                "edge_id": edge_id,
                "u": u,
                "v": v,
                "key": key,
                "length_m": data.lengths[edge_id],
                "highway": attributes.get("highway"),
                "bridge": attributes.get("bridge"),
                "oneway": attributes.get("oneway"),
                "population_u": graph.nodes[u].get("population", 0),
                "population_v": graph.nodes[v].get("population", 0),
            })

    print("Saved:", output_file)

export_edges(mst_edges, "bonn_mst_edges.csv")
export_edges(bridge_edges, "bonn_bridge_roads.csv")

print("\nBASELINE ANALYSIS COMPLETED")
print("=" * 65)
