import pickle
from pathlib import Path

import networkx as nx
import osmnx as ox

from .graph_utils import prepare_graph


# ---------------------------------------------------------
# PATHS
# ---------------------------------------------------------

ROOT = Path(__file__).resolve().parents[3]

INPUT_FILE = (
    ROOT.parent
    / "street_network_data_w_population"
    / "bonn_streets.pkl"
)

OUTPUT_DIR = ROOT / "data"
OUTPUT_FILE = OUTPUT_DIR / "bonn_streets_undirected.pkl"


# ---------------------------------------------------------
# LOAD ORIGINAL NETWORK
# ---------------------------------------------------------

print("=" * 65)
print("BONN ROAD NETWORK CONVERSION")
print("=" * 65)

print("\nLoading:", INPUT_FILE)

if not INPUT_FILE.exists():
    raise FileNotFoundError(INPUT_FILE)

with open(INPUT_FILE, "rb") as file:
    G_directed = pickle.load(file)

if not isinstance(G_directed, nx.MultiDiGraph):
    raise TypeError("Expected an OSMnx MultiDiGraph.")

print("\nORIGINAL NETWORK")
print("Nodes:", G_directed.number_of_nodes())
print("Directed edges:", G_directed.number_of_edges())
print("CRS:", G_directed.graph.get("crs"))


# ---------------------------------------------------------
# ORIGINAL POPULATION
# ---------------------------------------------------------

original_population = sum(
    max(0.0, float(data.get("population", 0) or 0))
    for _, data in G_directed.nodes(data=True)
)


# ---------------------------------------------------------
# CONVERT TO UNDIRECTED NETWORK
# ---------------------------------------------------------

print("\nConverting with OSMnx...")

G_undirected = ox.convert.to_undirected(G_directed)

print("\nCONVERTED NETWORK")
print("Graph type:", type(G_undirected).__name__)
print("Nodes:", G_undirected.number_of_nodes())
print("Undirected edges:", G_undirected.number_of_edges())
print("CRS:", G_undirected.graph.get("crs"))


# ---------------------------------------------------------
# VALIDATION
# ---------------------------------------------------------

assert isinstance(G_undirected, nx.MultiGraph)
assert not G_undirected.is_directed()

assert (
    G_directed.number_of_nodes()
    == G_undirected.number_of_nodes()
), "Node count changed during conversion."

converted_population = sum(
    max(0.0, float(data.get("population", 0) or 0))
    for _, data in G_undirected.nodes(data=True)
)

assert abs(
    original_population - converted_population
) < 1e-6, "Population changed during conversion."

components = list(nx.connected_components(G_undirected))

print("\nVALIDATION")
print("Population before:", original_population)
print("Population after:", converted_population)
print("Population preserved:", abs(
    original_population - converted_population
) < 1e-6)

print("Connected components:", len(components))
print("Largest component:", max(map(len, components)))
print("Smallest component:", min(map(len, components)))

# Check road lengths
missing_lengths = sum(
    1
    for _, _, _, attributes in G_undirected.edges(keys=True, data=True)
    if attributes.get("length") is None
)

print("Edges without length:", missing_lengths)


# ---------------------------------------------------------
# PREPARE INDEXED GRAPH
# ---------------------------------------------------------

print("\nPreparing indexed graph...")

data = prepare_graph(G_undirected)

print("Indexed nodes:", data.number_of_nodes)
print("Indexed edges:", data.number_of_edges)
print("Total population:", data.total_population)


# ---------------------------------------------------------
# SAVE
# ---------------------------------------------------------

OUTPUT_DIR.mkdir(parents=True, exist_ok=True)

with open(OUTPUT_FILE, "wb") as file:
    pickle.dump(G_undirected, file, protocol=pickle.HIGHEST_PROTOCOL)

print("\nSaved converted network:")
print(OUTPUT_FILE)

print("\nCONVERSION COMPLETED")
print("=" * 65)
