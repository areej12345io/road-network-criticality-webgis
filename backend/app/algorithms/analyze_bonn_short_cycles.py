import pickle
from pathlib import Path

import pandas as pd

from .graph_utils import prepare_graph, find_bridges
from .short_cycles import find_short_cycle

ROOT = Path(__file__).resolve().parents[3]

INPUT_FILE = ROOT / "data" / "bonn_streets_undirected.pkl"
OUTPUT_DIR = ROOT / "data" / "algorithm_baseline"
OUTPUT_FILE = OUTPUT_DIR / "bonn_short_cycle_analysis.csv"

print("=" * 65)
print("BONN ROAD NETWORK: SHORT-CYCLE ANALYSIS")
print("=" * 65)

with open(INPUT_FILE, "rb") as file:
    graph = pickle.load(file)

data = prepare_graph(graph)

print("\nNETWORK")
print("Nodes:", data.number_of_nodes)
print("Edges:", data.number_of_edges)

print("\nIdentifying bridges...")
bridge_edges = find_bridges(data)
print("Bridge edges:", len(bridge_edges))

results = []

for edge_id, (u, v, key, attributes) in enumerate(data.edges):

    alternative_path = find_short_cycle(data, edge_id)

    if alternative_path is None:
        alternative_edges = 0
        cycle_edges = 0
        alternative_length = 0.0
        has_alternative = False
    else:
        alternative_edges = len(alternative_path)
        cycle_edges = alternative_edges + 1
        alternative_length = sum(
            float(data.lengths[i]) for i in alternative_path
        )
        has_alternative = True

    results.append({
        "edge_id": edge_id,
        "from_node": u,
        "to_node": v,
        "road_length_m": float(data.lengths[edge_id]),
        "is_bridge": edge_id in bridge_edges,
        "has_alternative_path": has_alternative,
        "alternative_path_edges": alternative_edges,
        "cycle_edges": cycle_edges,
        "alternative_path_length_m": alternative_length,
        "short_cycle_le_3": (
            has_alternative and cycle_edges <= 3
        ),
    })

    if (edge_id + 1) % 500 == 0:
        print(f"Processed {edge_id + 1}/{data.number_of_edges} roads")

OUTPUT_DIR.mkdir(parents=True, exist_ok=True)

df = pd.DataFrame(results)
df.to_csv(OUTPUT_FILE, index=False)

print("\nRESULTS")
print("Total roads:", len(df))
print("Bridges:", int(df["is_bridge"].sum()))
print("Roads with alternative paths:", int(df["has_alternative_path"].sum()))
print("Roads in cycles of 3 links or fewer:", int(df["short_cycle_le_3"].sum()))

print("\nAlternative path edge-count distribution:")
print(
    df[df["has_alternative_path"]]["cycle_edges"]
    .value_counts()
    .sort_index()
    .head(15)
    .to_string()
)

print("\nSaved:", OUTPUT_FILE)
print("\nSHORT-CYCLE ANALYSIS COMPLETED")
print("=" * 65)
