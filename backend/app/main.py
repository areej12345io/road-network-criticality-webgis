
from pathlib import Path
import math
import pickle

import networkx as nx
import pandas as pd

from fastapi import FastAPI, HTTPException, Query
from fastapi.middleware.cors import CORSMiddleware
from shapely.geometry import LineString, mapping
from app.schemas.chat import ChatRequest
from app.services.chatbot import generate_response
# =====================================================
# APPLICATION CONFIGURATION
# =====================================================



app = FastAPI(
    title="RoadResilience AI",
    description="Bonn Road Network Criticality and Population Vulnerability WebGIS",
    version="2.0.0"
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=[
        "http://localhost:5173",
        "http://127.0.0.1:5173"
    ],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


# =====================================================
# PROJECT PATHS
# =====================================================

PROJECT_ROOT = Path(__file__).resolve().parents[3]

GRAPH_PATH = (
    PROJECT_ROOT
    / "street_network_data_w_population"
    / "bonn_streets.pkl"
)

DATA_ROOT = PROJECT_ROOT / "street_network_data" / "bonn_results"

MAPPING_PATH = (
    PROJECT_ROOT
    / "RoadResilience-AI"
    / "data"
    / "road_edge_mapping.csv"
)

CLASSIFICATION_PATH = (
    DATA_ROOT
    / "critical_link_results"
    / "Critical_Link_Classification.csv"
)

VULNERABILITY_PATH = (
    DATA_ROOT
    / "network_vulnerability_results"
    / "Network_Vulnerability_Results_Complete.csv"
)

RANKING_PATH = (
    DATA_ROOT
    / "paper_algorithm_results"
    / "Road_Ranking_Population.csv"
)

CUTSETS_PATH = (
    DATA_ROOT
    / "cut_set_results"
    / "Minimal_Cut_Set_Results.csv"
)


# =====================================================
# VALIDATE REQUIRED FILES
# =====================================================

REQUIRED_FILES = [
    GRAPH_PATH,
    MAPPING_PATH,
    CLASSIFICATION_PATH,
    VULNERABILITY_PATH,
    RANKING_PATH,
    CUTSETS_PATH
]

for path in REQUIRED_FILES:
    if not path.exists():
        raise FileNotFoundError(f"Required data file not found: {path}")


# =====================================================
# LOAD ORIGINAL BONN ROAD NETWORK
# =====================================================

print("\nLoading Bonn road network...")

with open(GRAPH_PATH, "rb") as file:
    G = pickle.load(file)

if not isinstance(G, nx.MultiDiGraph):
    raise TypeError("Expected a NetworkX MultiDiGraph.")

print("Network loaded.")
print("Nodes:", G.number_of_nodes())
print("Directed edges:", G.number_of_edges())


# =====================================================
# HELPER FUNCTIONS
# =====================================================

def normalise_id(value):
    """Normalise identifiers for consistent CSV joins."""

    if value is None or pd.isna(value):
        return ""

    if isinstance(value, float) and value.is_integer():
        return str(int(value))

    return str(value).strip()


def safe_value(value):
    """Convert pandas, NumPy and Python values into JSON-safe values."""

    if value is None:
        return None

    if hasattr(value, "item"):
        value = value.item()

    if isinstance(value, float) and math.isnan(value):
        return None

    if isinstance(value, (str, int, float, bool)):
        return value

    if isinstance(value, (list, tuple)):
        return [safe_value(v) for v in value]

    return str(value)


def road_id(row):
    """Return the stable three-part analysis road identifier."""

    return (
        normalise_id(row["from_node"]),
        normalise_id(row["to_node"]),
        normalise_id(row["edge_key"])
    )


def get_edge_geometry(u, v, attributes):
    """Return existing road geometry or construct a straight fallback."""

    geometry = attributes.get("geometry")

    if geometry is not None:
        return geometry

    node_u = G.nodes[u]
    node_v = G.nodes[v]

    return LineString([
        (node_u["x"], node_u["y"]),
        (node_v["x"], node_v["y"])
    ])


def csv_records(path):
    """Read CSV data while preserving road identifiers."""

    return pd.read_csv(path, encoding="utf-8-sig")


# =====================================================
# LOAD AND JOIN ANALYSIS DATA
# =====================================================

print("\nLoading research analysis datasets...")

classification_df = csv_records(CLASSIFICATION_PATH)
vulnerability_df = csv_records(VULNERABILITY_PATH)
ranking_df = csv_records(RANKING_PATH)
mapping_df = csv_records(MAPPING_PATH)
cutsets_df = csv_records(CUTSETS_PATH)

# Validate completed network-efficiency results.

vulnerability_df["efficiency_loss_percentage"] = pd.to_numeric(
    vulnerability_df["efficiency_loss_percentage"],
    errors="coerce"
)

vulnerability_df["remaining_efficiency"] = pd.to_numeric(
    vulnerability_df["remaining_efficiency"],
    errors="coerce"
)

if vulnerability_df["efficiency_loss_percentage"].isna().any():
    raise ValueError(
        "Incomplete efficiency-loss values found in vulnerability CSV."
    )

if vulnerability_df["remaining_efficiency"].isna().any():
    raise ValueError(
        "Incomplete remaining-efficiency values found in vulnerability CSV."
    )

print(
    "Completed efficiency values:",
    vulnerability_df["efficiency_loss_percentage"].count()
)
# Check expected dataset sizes.

if len(classification_df) != 7891:
    raise ValueError(
        f"Expected 7891 classification records, got {len(classification_df)}"
    )

if len(vulnerability_df) != 7891:
    raise ValueError(
        f"Expected 7891 vulnerability records, got {len(vulnerability_df)}"
    )

if len(ranking_df) != 7891:
    raise ValueError(
        f"Expected 7891 ranking records, got {len(ranking_df)}"
    )

if len(mapping_df) != 7891:
    raise ValueError(
        f"Expected 7891 mapping records, got {len(mapping_df)}"
    )


# Build lookup dictionaries.

vulnerability_lookup = {
    road_id(row): row.to_dict()
    for _, row in vulnerability_df.iterrows()
}

ranking_lookup = {
    road_id(row): row.to_dict()
    for _, row in ranking_df.iterrows()
}

mapping_lookup = {
    (
        normalise_id(row["from_node"]),
        normalise_id(row["to_node"]),
        normalise_id(row["analysis_edge_key"])
    ): row.to_dict()
    for _, row in mapping_df.iterrows()
}


# Join all analysis attributes.

ANALYSIS_ROADS = {}

for _, row in classification_df.iterrows():

    identifier = road_id(row)

    if identifier in ANALYSIS_ROADS:
        raise ValueError(f"Duplicate classification road: {identifier}")

    vulnerability = vulnerability_lookup.get(identifier)
    ranking = ranking_lookup.get(identifier)
    road_mapping = mapping_lookup.get(identifier)

    if vulnerability is None:
        raise ValueError(f"Missing vulnerability record: {identifier}")

    if ranking is None:
        raise ValueError(f"Missing ranking record: {identifier}")

    if road_mapping is None:
        raise ValueError(f"Missing mapping record: {identifier}")

    if road_mapping.get("status") != "MATCHED":
        raise ValueError(f"Unmatched original road: {identifier}")

    ANALYSIS_ROADS[identifier] = {
        **row.to_dict(),
        "vulnerability": vulnerability,
        "ranking": ranking,
        "mapping": road_mapping
    }


if len(ANALYSIS_ROADS) != 7891:
    raise ValueError("Final joined road count is incorrect.")


print("Classification records:", len(classification_df))
print("Vulnerability records:", len(vulnerability_df))
print("Ranking records:", len(ranking_df))
print("Validated road mappings:", len(mapping_df))
print("Joined analysis roads:", len(ANALYSIS_ROADS))


# =====================================================
# LOAD ORIGINAL GRAPH FEATURES FOR ANALYSIS ROADS
# =====================================================

print("\nValidating original road geometries...")

ROAD_FEATURES = {}

for identifier, analysis in ANALYSIS_ROADS.items():

    road_mapping = analysis["mapping"]

    u = int(road_mapping["original_from_node"])
    v = int(road_mapping["original_to_node"])
    key = normalise_id(road_mapping["original_edge_key"])

    edge_data = G.get_edge_data(u, v)

    if edge_data is None:
        raise ValueError(
            f"Original graph edge not found: {u}, {v}, {key}"
        )

    matching_attributes = None

    for original_key, attributes in edge_data.items():
        if normalise_id(original_key) == key:
            matching_attributes = attributes
            break

    if matching_attributes is None:
        raise ValueError(
            f"Original graph key not found: {u}, {v}, {key}"
        )

    ROAD_FEATURES[identifier] = {
        "u": u,
        "v": v,
        "key": key,
        "attributes": matching_attributes
    }


print("Original road geometries validated:", len(ROAD_FEATURES))


# =====================================================
# ROOT ENDPOINT
# =====================================================

@app.get("/")
def home():
    return {
        "application": "RoadResilience AI",
        "study_area": "Bonn, Germany",
        "status": "running",
        "version": "2.0.0"
    }


# =====================================================
# HEALTH CHECK
# =====================================================

@app.get("/health")
def health():
    return {
        "status": "healthy",
        "network_loaded": True,
        "analysis_loaded": True,
        "nodes": G.number_of_nodes(),
        "directed_edges": G.number_of_edges(),
        "analysis_roads": len(ANALYSIS_ROADS)
    }


# =====================================================
# NETWORK SUMMARY
# =====================================================

@app.get("/api/network/summary")
def network_summary():

    population_values = [
        float(data.get("population", 0) or 0)
        for _, data in G.nodes(data=True)
    ]

    road_lengths = [
        float(data["length"])
        for _, _, _, data in G.edges(keys=True, data=True)
        if data.get("length") is not None
    ]

    return {
        "study_area": "Bonn, Germany",
        "graph_type": type(G).__name__,
        "directed": G.is_directed(),
        "multigraph": G.is_multigraph(),
        "crs": G.graph.get("crs"),
        "total_nodes": G.number_of_nodes(),
        "total_edges": G.number_of_edges(),
        "population_attribute_sum": sum(population_values),
        "nodes_with_population": sum(v > 0 for v in population_values),
        "nodes_without_population": sum(v <= 0 for v in population_values),
        "total_edge_length_km": round(sum(road_lengths) / 1000, 2)
    }


# =====================================================
# POPULATION SUMMARY
# =====================================================

@app.get("/api/network/population")
def population_summary():

    values = [
        float(data.get("population", 0) or 0)
        for _, data in G.nodes(data=True)
    ]

    positive_values = [v for v in values if v > 0]

    return {
        "total_nodes": len(values),
        "nodes_with_population": len(positive_values),
        "nodes_without_population": len(values) - len(positive_values),
        "population_attribute_sum": sum(values),
        "minimum_positive_population": (
            min(positive_values) if positive_values else 0
        ),
        "maximum_population": max(values) if values else 0,
        "mean_positive_population": (
            round(sum(positive_values) / len(positive_values), 2)
            if positive_values else 0
        )
    }


# =====================================================
# ORIGINAL NETWORK ROADS GEOJSON
# =====================================================

@app.get("/api/network/roads")
def get_roads(
    limit: int = Query(default=2000, ge=1, le=13775)
):

    features = []

    for index, (u, v, key, data) in enumerate(
        G.edges(keys=True, data=True)
    ):

        if index >= limit:
            break

        geometry = get_edge_geometry(u, v, data)

        properties = {
            "source": safe_value(u),
            "target": safe_value(v),
            "edge_key": safe_value(key),
            "road_name": safe_value(data.get("name")),
            "highway": safe_value(data.get("highway")),
            "length_m": safe_value(data.get("length")),
            "speed_kph": safe_value(data.get("speed_kph")),
            "travel_time": safe_value(data.get("travel_time")),
            "oneway": safe_value(data.get("oneway")),
            "bridge": safe_value(data.get("bridge")),
            "tunnel": safe_value(data.get("tunnel")),
            "lanes": safe_value(data.get("lanes"))
        }

        features.append({
            "type": "Feature",
            "geometry": mapping(geometry),
            "properties": properties
        })

    return {
        "type": "FeatureCollection",
        "features": features,
        "returned_edges": len(features),
        "total_edges": G.number_of_edges(),
        "crs": "EPSG:4326"
    }


# =====================================================
# NETWORK NODES GEOJSON
# =====================================================

@app.get("/api/network/nodes")
def get_nodes(
    limit: int = Query(default=2000, ge=1, le=5820)
):

    features = []

    for node_id, data in list(G.nodes(data=True))[:limit]:

        if "x" not in data or "y" not in data:
            continue

        features.append({
            "type": "Feature",
            "geometry": {
                "type": "Point",
                "coordinates": [
                    float(data["x"]),
                    float(data["y"])
                ]
            },
            "properties": {
                "node_id": safe_value(node_id),
                "population": safe_value(data.get("population", 0)),
                "street_count": safe_value(data.get("street_count"))
            }
        })

    return {
        "type": "FeatureCollection",
        "features": features,
        "returned_nodes": len(features),
        "total_nodes": G.number_of_nodes(),
        "crs": "EPSG:4326"
    }


# =====================================================
# ANALYSIS SUMMARY
# =====================================================

@app.get("/api/analysis/summary")
def analysis_summary():

    criticality_counts = (
        classification_df["criticality"]
        .fillna("Unknown")
        .value_counts()
        .to_dict()
    )

    efficiency_values = pd.to_numeric(
        vulnerability_df["efficiency_loss_percentage"],
        errors="coerce"
    ).dropna()

    affected_values = pd.to_numeric(
        classification_df["worst_case_people_cut_off"],
        errors="coerce"
    ).dropna()

    return {
    "total_analysis_roads": len(ANALYSIS_ROADS),

    "roads_with_efficiency_results": int(
        efficiency_values.count()
    ),
    "roads_missing_efficiency_results": int(
        len(vulnerability_df) - efficiency_values.count()
    ),

    "criticality_distribution": {
        str(k): int(v)
        for k, v in criticality_counts.items()
    },
        "bridge_roads": int(
            classification_df["is_single_link_bridge"].astype(str)
            .str.lower().isin(["true", "1"]).sum()
        ),
        "roads_in_two_link_cut_sets": int(
            (pd.to_numeric(
                classification_df["two_link_cut_sets"],
                errors="coerce"
            ).fillna(0) > 0).sum()
        ),
        "roads_with_short_cycles": int(
            classification_df["short_cycle_exists"].astype(str)
            .str.lower().isin(["true", "1"]).sum()
        ),
        "mean_efficiency_loss_percentage": (
            round(float(efficiency_values.mean()), 4)
            if not efficiency_values.empty else 0
        ),
        "maximum_efficiency_loss_percentage": (
            round(float(efficiency_values.max()), 4)
            if not efficiency_values.empty else 0
        ),
        "maximum_worst_case_people_cut_off": (
            float(affected_values.max())
            if not affected_values.empty else 0
        ),
        "cut_set_records": len(cutsets_df)
    }


# =====================================================
# ANALYSIS ROADS GEOJSON
# =====================================================

@app.get("/api/analysis/roads")
def get_analysis_roads(
    limit: int = Query(default=7891, ge=1, le=7891),
    criticality: str | None = None,
    min_efficiency_loss: float | None = None
):

    features = []

    for identifier, analysis in ANALYSIS_ROADS.items():

        classification = analysis
        vulnerability = analysis["vulnerability"]
        ranking = analysis["ranking"]

        road_class = str(classification.get("criticality", "Unknown"))

        if criticality and road_class.lower() != criticality.lower():
            continue

        efficiency_loss = pd.to_numeric(
            pd.Series([vulnerability.get("efficiency_loss_percentage")]),
            errors="coerce"
        ).iloc[0]

        if min_efficiency_loss is not None:
            if pd.isna(efficiency_loss) or efficiency_loss < min_efficiency_loss:
                continue

        road = ROAD_FEATURES[identifier]

        geometry = get_edge_geometry(
            road["u"],
            road["v"],
            road["attributes"]
        )

        properties = {
            "analysis_from_node": identifier[0],
            "analysis_to_node": identifier[1],
            "analysis_edge_key": identifier[2],

            "road_name": safe_value(ranking.get("road_name")),
            "road_length_m": safe_value(classification.get("road_length_m")),
            "highway": safe_value(road["attributes"].get("highway")),

            "criticality": road_class,
            "is_single_link_bridge": safe_value(
                classification.get("is_single_link_bridge")
            ),
            "single_link_cut_sets": safe_value(
                classification.get("single_link_cut_sets")
            ),
            "two_link_cut_sets": safe_value(
                classification.get("two_link_cut_sets")
            ),
            "three_link_cut_sets": safe_value(
                classification.get("three_link_cut_sets")
            ),
            "short_cycle_exists": safe_value(
                classification.get("short_cycle_exists")
            ),

            "worst_case_people_cut_off": safe_value(
                classification.get("worst_case_people_cut_off")
            ),
            "breakups_participated": safe_value(
                ranking.get("breakups_participated")
            ),
            "population_ranking": safe_value(ranking.get("rank")),

            "vulnerability_rank": safe_value(
                vulnerability.get("vulnerability_rank")
            ),
            "number_of_components": safe_value(
                vulnerability.get("number_of_components")
            ),
            "largest_component_nodes": safe_value(
                vulnerability.get("largest_component_nodes")
            ),
            "disconnected_node_pairs": safe_value(
                vulnerability.get("disconnected_node_pairs")
            ),
            "efficiency_loss_percentage": safe_value(efficiency_loss)
        }

        features.append({
            "type": "Feature",
            "geometry": mapping(geometry),
            "properties": properties
        })

        if len(features) >= limit:
            break

    return {
        "type": "FeatureCollection",
        "features": features,
        "returned_roads": len(features),
        "total_analysis_roads": len(ANALYSIS_ROADS),
        "filters": {
            "criticality": criticality,
            "min_efficiency_loss": min_efficiency_loss
        },
        "crs": "EPSG:4326"
    }



# =====================================================
# CRITICALITY ENDPOINT
# =====================================================

@app.get("/api/analysis/criticality")
def criticality_analysis():

    counts = (
        classification_df["criticality"]
        .fillna("Unknown")
        .value_counts()
        .to_dict()
    )

    return {
        "total_roads": len(classification_df),
        "classes": [
            {
                "criticality": str(name),
                "road_count": int(count)
            }
            for name, count in counts.items()
        ]
    }


# =====================================================
# VULNERABILITY ENDPOINT
# =====================================================

@app.get("/api/analysis/vulnerability")
def vulnerability_analysis(
    limit: int = Query(default=100, ge=1, le=7891)
):

    records = vulnerability_df.copy()

    records["efficiency_loss_percentage"] = pd.to_numeric(
        records["efficiency_loss_percentage"],
        errors="coerce"
    )

    records = records.sort_values(
        "efficiency_loss_percentage",
        ascending=False,
        na_position="last"
    ).head(limit)

    return {
        "returned_records": len(records),
        "records": [
            {
                key: safe_value(value)
                for key, value in row.items()
            }
            for row in records.to_dict(orient="records")
        ]
    }


# =====================================================
# MINIMAL CUT-SET ENDPOINT
# =====================================================

@app.get("/api/analysis/cut-sets")
def cut_set_analysis(
    limit: int = Query(default=100, ge=1, le=20000)
):

    records = cutsets_df.head(limit).to_dict(orient="records")

    return {
        "total_cut_sets": len(cutsets_df),
        "returned_cut_sets": len(records),
        "records": [
            {
                key: safe_value(value)
                for key, value in row.items()
            }
            for row in records
        ]
    }


# =====================================================================
# CUT-SET SUPPORT
# ---------------------------------------------------------------------
# HOW TO INSTALL
#   1. In main.py, DELETE the old "MINIMAL CUT-SET ENDPOINT" section
#      (the heading comment + the function `cut_set_analysis`).
#   2. Paste this whole file at the VERY END of main.py.
#
# It needs these names that already exist in main.py:
#   G, ANALYSIS_ROADS, ROAD_FEATURES, cutsets_df, normalise_id,
#   safe_value, app, Query, HTTPException, nx
# =====================================================================

import re

EDGE_ID_PATTERN = re.compile(r"^\s*(-?\d+)-(-?\d+)-(\d+)\s*$")


def parse_edge_id(text):
    """'2703359-2703430-0' -> ('2703359', '2703430', '0'), else None."""

    match = EDGE_ID_PATTERN.match(str(text))

    if match is None:
        return None

    return tuple(normalise_id(part) for part in match.groups())


def identifier_text(identifier):
    """('a', 'b', 'k') -> 'a-b-k' (same format as the GeoJSON properties)."""

    return "-".join(identifier)


def resolve_analysis_road(text):
    """
    Map a cut-set edge string to the analysis-road identifier used in
    ANALYSIS_ROADS / the GeoJSON. The research analysis is UNDIRECTED,
    so (a, b, k) and (b, a, k) are the same road: try both orientations.
    """

    parsed = parse_edge_id(text)

    if parsed is None:
        return None

    a, b, k = parsed

    if (a, b, k) in ANALYSIS_ROADS:
        return (a, b, k)

    if (b, a, k) in ANALYSIS_ROADS:
        return (b, a, k)

    return None


# ---------------------------------------------------------------------
# Undirected analysis graph (the graph used by the research method).
# One edge per analysis road. The edge key is the analysis identifier,
# so parallel roads between the same two nodes stay distinct.
# Node ids are those of the original Bonn graph (via road_edge_mapping).
# ---------------------------------------------------------------------

UNDIRECTED_ANALYSIS_GRAPH = nx.MultiGraph()

for _identifier, _road in ROAD_FEATURES.items():
    UNDIRECTED_ANALYSIS_GRAPH.add_edge(
        _road["u"], _road["v"], key=_identifier
    )


def node_population(node):
    return float(G.nodes[node].get("population", 0) or 0)


TOTAL_ANALYSIS_POPULATION = sum(
    node_population(n) for n in UNDIRECTED_ANALYSIS_GRAPH.nodes
)

BASELINE_COMPONENTS = nx.number_connected_components(
    UNDIRECTED_ANALYSIS_GRAPH
)

print("\nUndirected analysis graph built.")
print("Nodes:", UNDIRECTED_ANALYSIS_GRAPH.number_of_nodes())
print("Roads:", UNDIRECTED_ANALYSIS_GRAPH.number_of_edges())
print("Connected components before any removal:", BASELINE_COMPONENTS)
print("Population in analysis graph:", round(TOTAL_ANALYSIS_POPULATION))


# ---------------------------------------------------------------------
# Resolve every cut-set record once, at start-up.
# ---------------------------------------------------------------------

CUTSET_RECORDS = []
CUTSET_BY_ID = {}
CUTSET_IDENTIFIERS = {}

_unresolved_edges = 0
_link_count_mismatch = 0

for _row in cutsets_df.to_dict(orient="records"):

    record = {key: safe_value(value) for key, value in _row.items()}
    cut_set_id = normalise_id(_row.get("cut_set_id"))
    record["cut_set_id"] = cut_set_id

    edge_texts = [
        part.strip()
        for part in str(_row.get("removed_edges") or "").split("|")
        if part.strip()
    ]

    resolved = []
    unresolved = []

    for text in edge_texts:
        identifier = resolve_analysis_road(text)

        if identifier is None:
            unresolved.append(text)
        else:
            resolved.append(identifier)

    _unresolved_edges += len(unresolved)

    try:
        if int(record.get("number_of_removed_links")) != len(edge_texts):
            _link_count_mismatch += 1
    except (TypeError, ValueError):
        _link_count_mismatch += 1

    record["resolved_road_ids"] = [identifier_text(i) for i in resolved]
    record["unresolved_edges"] = unresolved

    if cut_set_id in CUTSET_BY_ID:
        print(f"WARNING: duplicate cut_set_id {cut_set_id}")

    CUTSET_RECORDS.append(record)
    CUTSET_BY_ID[cut_set_id] = record
    CUTSET_IDENTIFIERS[cut_set_id] = resolved

print("\nCut-set records:", len(CUTSET_RECORDS))
print("Unresolved removed-edge IDs:", _unresolved_edges)
print("Records whose link count != edges listed:", _link_count_mismatch)

if _unresolved_edges:
    print(
        "WARNING: some removed_edges do not match any analysis road. "
        "Check the ID format in the cut-set CSV."
    )


# =====================================================
# CUT-SET LIST ENDPOINT
# =====================================================

@app.get("/api/analysis/cut-sets")
def cut_set_analysis(
    limit: int = Query(default=100, ge=1, le=20000)
):

    records = CUTSET_RECORDS[:limit]

    return {
        "total_cut_sets": len(CUTSET_RECORDS),
        "returned_cut_sets": len(records),
        "unresolved_edge_ids": _unresolved_edges,
        "records": records
    }


# =====================================================
# SINGLE CUT-SET DETAIL: REAL COMPONENT MEMBERSHIP
# =====================================================

def component_label(index):
    return chr(65 + index) if index < 26 else f"C{index + 1}"


@app.get("/api/analysis/cut-sets/{cut_set_id}")
def cut_set_detail(cut_set_id: str):

    cut_set_id = cut_set_id.strip()
    record = CUTSET_BY_ID.get(cut_set_id)

    if record is None:
        raise HTTPException(
            status_code=404,
            detail=f"Cut set not found: {cut_set_id}"
        )

    if record["unresolved_edges"]:
        raise HTTPException(
            status_code=422,
            detail=(
                "These removed edges do not match any analysis road: "
                + ", ".join(record["unresolved_edges"])
            )
        )

    removed = CUTSET_IDENTIFIERS[cut_set_id]

    # Remove ALL links of the cut set together, then recompute
    # components on the undirected analysis graph.
    graph = UNDIRECTED_ANALYSIS_GRAPH.copy()

    for identifier in removed:
        road = ROAD_FEATURES[identifier]
        graph.remove_edge(road["u"], road["v"], key=identifier)

    components = sorted(
        (set(c) for c in nx.connected_components(graph)),
        key=lambda c: (-len(c), min(c))
    )

    node_component = {}
    component_summaries = []

    for index, members in enumerate(components):

        for node in members:
            node_component[node] = index

        component_summaries.append({
            "index": index,
            "label": component_label(index),
            "is_largest": index == 0,
            "nodes": len(members),
            "population": round(
                sum(node_population(n) for n in members), 3
            )
        })

    # Roads (not removed) that belong to a component other than the
    # largest one. Everything else is in the largest component.
    removed_set = set(removed)
    component_roads = {}

    for identifier, road in ROAD_FEATURES.items():

        if identifier in removed_set:
            continue

        index = node_component[road["u"]]

        if index != 0:
            component_roads.setdefault(str(index), []).append(
                identifier_text(identifier)
            )

    # Real node markers for every node outside the largest component.
    node_features = []

    for index, members in enumerate(components):

        if index == 0:
            continue

        for node in sorted(members):

            data = G.nodes[node]

            if "x" not in data or "y" not in data:
                continue

            node_features.append({
                "type": "Feature",
                "geometry": {
                    "type": "Point",
                    "coordinates": [
                        float(data["x"]),
                        float(data["y"])
                    ]
                },
                "properties": {
                    "node_id": safe_value(node),
                    "component": index,
                    "component_label": component_label(index),
                    "population": node_population(node)
                }
            })

    nodes_outside = sum(len(c) for c in components[1:])
    people_outside = sum(
        s["population"] for s in component_summaries[1:]
    )

    percent_outside = (
        people_outside / TOTAL_ANALYSIS_POPULATION * 100
        if TOTAL_ANALYSIS_POPULATION > 0 else 0
    )

    # Compare the recomputation with the research CSV.
    csv_sizes = sorted(
        (int(x) for x in re.findall(
            r"\d+", str(record.get("component_sizes") or "")
        )),
        reverse=True
    )
    computed_sizes = [len(c) for c in components]

    try:
        csv_people = float(record.get("people_cut_off"))
    except (TypeError, ValueError):
        csv_people = None

    verification = {
        "component_count_match": (
            record.get("number_of_components") == len(components)
        ),
        "component_sizes_match": csv_sizes == computed_sizes,
        "people_cut_off_match": (
            csv_people is not None
            and abs(csv_people - people_outside) <= 0.5
        ),
        "csv_component_sizes": csv_sizes,
        "computed_component_sizes": computed_sizes,
        "baseline_components_before_removal": BASELINE_COMPONENTS
    }

    return {
        "cut_set_id": cut_set_id,
        "record": record,
        "removed_roads": [
            {
                "road_id": identifier_text(identifier),
                "road_name": safe_value(
                    ANALYSIS_ROADS[identifier]["ranking"].get("road_name")
                ),
                "road_length_m": safe_value(
                    ANALYSIS_ROADS[identifier].get("road_length_m")
                )
            }
            for identifier in removed
        ],
        "components": component_summaries,
        "component_roads": component_roads,
        "disconnected_nodes": {
            "type": "FeatureCollection",
            "features": node_features
        },
        "computed": {
            "nodes_cut_off": nodes_outside,
            "people_cut_off": round(people_outside, 3),
            "percent_population_cut_off": round(percent_outside, 4),
            "total_population": round(TOTAL_ANALYSIS_POPULATION, 3),
            "total_nodes": UNDIRECTED_ANALYSIS_GRAPH.number_of_nodes()
        },
        "verification": verification
    }
# =====================================================
# ROAD RESILIENCE CHATBOT
# =====================================================

@app.post("/api/chat")
def chat(request: ChatRequest):

    # Collect verified information from existing analysis functions.
    # Collect verified information from existing analysis functions.
    network = network_summary()
    summary = analysis_summary()
    vulnerability = vulnerability_analysis(limit=1)

    # Enrich vulnerability records with original road names.
    vulnerability_records = vulnerability["records"]

    for record in vulnerability_records:
        identifier = road_id(record)
        analysis = ANALYSIS_ROADS.get(identifier)

        if analysis:
            record["road_name"] = safe_value(
                analysis["ranking"].get("road_name")
            )
        else:
            record["road_name"] = None

    data = {
        "nodes": network["total_nodes"],
        "directed_edges": network["total_edges"],
        "analysis_roads": summary["total_analysis_roads"],
        "total_population": TOTAL_ANALYSIS_POPULATION,
        "summary": summary,
        "vulnerability": vulnerability_records
    }
    data = {
        "nodes": network["total_nodes"],
        "directed_edges": network["total_edges"],
        "analysis_roads": summary["total_analysis_roads"],
        "total_population": TOTAL_ANALYSIS_POPULATION,
        "summary": summary,
        "vulnerability": vulnerability["records"]
    }

    # Generate a deterministic chatbot response.
    result = generate_response(request.message, data)

    # Retrieve actual details for an individual cut set.
    if result["intent"] == "cut_set_detail":

        cut_set_id = result.get("cut_set_id")

        try:
            details = cut_set_detail(cut_set_id)

            result["cut_set_details"] = {
                "cut_set_id": details["cut_set_id"],
                "removed_roads": details["removed_roads"],
                "components": details["components"],
                "computed": details["computed"],
                "verification": details["verification"]
            }

            removed_roads = ", ".join(
                road["road_name"]
                for road in details["removed_roads"]
            )

            result["answer"] = (
                f"Cut set {cut_set_id} removes the following road(s): "
                f"{removed_roads}. "
                f"The removal creates "
                f"{len(details['components'])} network components. "
                f"It disconnects {details['computed']['nodes_cut_off']} "
                f"nodes containing "
                f"{details['computed']['people_cut_off']:,.0f} people."
            )

        except HTTPException as exc:
            result["answer"] = (
                f"I couldn't retrieve cut set {cut_set_id}: {exc.detail}"
            )

    return result