
import pickle
import time
from pathlib import Path

from .graph_utils import prepare_graph, find_bridges, count_components
from .cut_sets import (
    minimum_spanning_tree_edges,
    find_candidate_cut_sets,
    is_minimal_cut_set,
)

ROOT = Path(__file__).resolve().parents[3]
INPUT_FILE = ROOT / "data" / "bonn_streets_undirected.pkl"

SAMPLE_SIZE = 1000
MAX_LINKS = 2

CONFIGURATIONS = [
    {"max_components": 2, "label": "ORIGINAL: 2 COMPONENTS"},
    {"max_components": 3, "label": "EXTENDED: 3 COMPONENTS"},
]


def run_benchmark(data, sample_edges, max_components, label):
    print("\n" + "=" * 65)
    print(label)
    print("=" * 65)

    print("Sample MST edges:", len(sample_edges))
    print("Maximum removed roads:", MAX_LINKS)
    print("Maximum components:", max_components)

    print("\nGenerating candidates...")
    start = time.perf_counter()

    candidates = find_candidate_cut_sets(
        data,
        spanning_tree_edges=sample_edges,
        max_links=MAX_LINKS,
        max_components=max_components,
    )

    candidate_time = time.perf_counter() - start

    print("Candidates:", len(candidates))
    print("Generation time:", round(candidate_time, 3), "seconds")

    print("\nFiltering minimal cut sets...")
    start = time.perf_counter()

    minimal_sets = {
        candidate
        for candidate in candidates
        if is_minimal_cut_set(
            data,
            candidate,
            max_components=max_components,
        )
    }

    filter_time = time.perf_counter() - start

    print("Minimal cut sets:", len(minimal_sets))
    print("Filtering time:", round(filter_time, 3), "seconds")

    print("\nCUT-SET DISTRIBUTION")

    for size in range(1, MAX_LINKS + 1):
        count = sum(
            1 for cut in minimal_sets if len(cut) == size
        )
        print(f"{size}-road cut sets:", count)

    print("\nCOMPONENT DISTRIBUTION")

    for component_count in range(2, max_components + 1):
        count = sum(
            1
            for cut in minimal_sets
            if count_components(data, cut) == component_count
        )
        print(
            f"{component_count}-component cut sets:",
            count,
        )

    bridge_edges = find_bridges(data)
    expected_bridges = bridge_edges.intersection(sample_edges)

    actual_single_cuts = {
        next(iter(cut))
        for cut in minimal_sets
        if len(cut) == 1
    }

    print("\nBRIDGE VALIDATION")
    print("Sampled bridges:", len(expected_bridges))
    print("Detected single-road cut sets:", len(actual_single_cuts))
    print("Bridge validation:", expected_bridges == actual_single_cuts)

    if expected_bridges != actual_single_cuts:
        print("Missing:", expected_bridges - actual_single_cuts)
        print("Unexpected:", actual_single_cuts - expected_bridges)

    total_time = candidate_time + filter_time

    print("\nTIMING")
    print("Candidate generation:", round(candidate_time, 3), "seconds")
    print("Minimality filtering:", round(filter_time, 3), "seconds")
    print("Total:", round(total_time, 3), "seconds")

    return {
        "label": label,
        "candidates": len(candidates),
        "minimal_sets": len(minimal_sets),
        "candidate_time": candidate_time,
        "filter_time": filter_time,
        "total_time": total_time,
        "bridge_validation": expected_bridges == actual_single_cuts,
    }


def main():
    print("=" * 65)
    print("BONN: TWO-COMPONENT VS THREE-COMPONENT BENCHMARK")
    print("=" * 65)

    with open(INPUT_FILE, "rb") as file:
        graph = pickle.load(file)

    data = prepare_graph(graph)

    print("\nNodes:", data.number_of_nodes)
    print("Edges:", data.number_of_edges)

    print("\nBuilding MST...")
    start = time.perf_counter()

    mst_edges = minimum_spanning_tree_edges(data)

    print("MST edges:", len(mst_edges))
    print("MST time:", round(time.perf_counter() - start, 3), "seconds")

    ordered_edges = sorted(mst_edges)

    sample_size = min(SAMPLE_SIZE, len(ordered_edges))

    if sample_size == 1:
        sample_edges = {ordered_edges[0]}
    else:
        sample_indices = [
            round(i * (len(ordered_edges) - 1) / (sample_size - 1))
            for i in range(sample_size)
        ]
        sample_edges = {
            ordered_edges[i] for i in sample_indices
        }

    results = []

    for configuration in CONFIGURATIONS:
        result = run_benchmark(
            data,
            sample_edges,
            max_components=configuration["max_components"],
            label=configuration["label"],
        )
        results.append(result)

    print("\n" + "=" * 65)
    print("FINAL COMPARISON")
    print("=" * 65)

    for result in results:
        print("\n", result["label"])
        print("Candidates:", result["candidates"])
        print("Minimal sets:", result["minimal_sets"])
        print("Total time:", round(result["total_time"], 3), "seconds")
        print("Bridge validation:", result["bridge_validation"])

    print("\nBENCHMARK COMPLETED")
    print("=" * 65)


if __name__ == "__main__":
    main()
