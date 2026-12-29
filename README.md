# RoadResilience
### A WebGIS for Road Network Criticality, Structural Vulnerability and Population Disconnection in Bonn, Germany

RoadResilience AI is a geospatial network analysis and visualization platform developed to investigate how disruptions to individual roads or combinations of roads can affect network connectivity and the population that depends on it.

The project combines graph-theoretic algorithms, population-aware network analysis and an interactive WebGIS to identify structurally important road links, evaluate network vulnerability and examine potential disconnection scenarios across Bonn, Germany.

Rather than treating every road equally, the platform considers both the structural role of a road in the network and the population that could be affected when connectivity is lost.

---

## Application Preview

The application provides an interactive map for exploring the road network and its analysis results.

### 1. Bonn Road Network

![Bonn road network overview](docs/overview_1.png)

### 2. Road Criticality Analysis

![Road criticality analysis](docs/bonn_criticality_2026-12-20.png)

### 3. Population Vulnerability Analysis

![Population vulnerability analysis](docs/bonn_vulnerability_2026-12-20.png)

### 4. Minimal Cut Set Analysis – Cut Set 329

![Minimal cut set 329](docs/bonn_cutsets_cutset_329_2026-12-20.png)

### 5. Minimal Cut Set Analysis – Cut Set 2115

![Minimal cut set 2115](docs/bonn_cutsets_cutset_2115_2026-12-20.png)

---

## Project Objectives

The main objective is to understand how road-network structure influences accessibility and population connectivity under potential road disruptions.

The project focuses on five questions:

- Which roads play the most important structural role in maintaining network connectivity?
- Which road links are critical because their removal can disconnect parts of the network?
- How does network efficiency change when important roads become unavailable?
- Which combinations of road failures can divide the network into disconnected components?
- How many people could be affected by these potential network disruptions?

The resulting analysis provides a foundation for road-network resilience assessment, infrastructure planning and population-aware transport analysis.

---

## Study Area and Network Dataset

<text>**Study area:** Bonn, North Rhine-Westphalia, Germany</text>

The current analysis uses a population-enhanced road network prepared for Bonn.

| Network characteristic | Value |
|---|---:|
| Study area | Bonn, Germany |
| Graph representation | Directed MultiDiGraph |
| Total nodes | 5,820 |
| Directed edges | 13,775 |
| Undirected analysis roads | 7,891 |
| Population represented | 321,413 |
| Nodes with population attributes | 4,884 |
| Nodes without population attributes | 936 |

The network is represented as a graph, where intersections and network locations form vertices and road segments form edges. Population attributes are associated with network nodes to support population-impact calculations.

The directed network preserves the original road-network structure, while selected analyses use an undirected representation where appropriate.

*Population values are associated with the prepared network and should be interpreted as model inputs rather than direct measurements of the number of people affected by an actual road closure.*

---

## Analytical Methods and Algorithms

The analytical framework is based on graph theory and network resilience methods. It follows the critical-link and network-breakup concepts presented in Vodák et al. (2019), with additional population-oriented analysis.

### 1. Road Network Preparation

The original road graph is processed to support consistent network analysis.

Main operations include:

- Loading and validating the road graph.
- Preserving node and edge attributes.
- Handling directed and undirected graph representations.
- Extracting road lengths and network connectivity information.
- Associating population attributes with network nodes.
- Preparing edge identifiers for linking analytical results to geographic features.

This preparation ensures that algorithmic results can be related back to individual road segments in the WebGIS.

### 2. Minimum Spanning Tree Analysis

A minimum spanning tree (MST) is calculated to examine the minimum-length set of connections required to maintain connectivity in a connected, undirected representation of the network.

The MST provides a structural reference for understanding how the network can remain connected using a subset of its roads.

It is used as part of the network-structure analysis and supports the identification of important connections and potential weak points.

### 3. Critical Road Link Identification

Critical-link analysis examines the consequences of removing individual road connections.

The analysis focuses on structural importance, including:

- Identification of bridge edges.
- Detection of roads whose removal disconnects the network.
- Assessment of changes in network connectivity.
- Classification of road links according to their structural criticality.

Bridge detection is particularly useful because a bridge is an edge whose removal increases the number of connected components in an undirected graph.

### 4. Network Vulnerability and Efficiency Loss

Network vulnerability analysis investigates how the removal of important links changes the structure and performance of the road network.

The framework evaluates network connectivity and efficiency under potential disruption scenarios.

This makes it possible to distinguish roads that are important for maintaining network structure from roads whose removal has a more limited effect.

### 5. Minimal Cut Set Analysis

A minimal cut set is a set of road links whose simultaneous removal disconnects a network, where no proper subset of that set is sufficient to produce the same disconnection.

The implementation investigates:

- Single-link minimal cut sets.
- Two-link minimal cut sets.
- Network breakup scenarios.
- Connected components resulting from link removals.
- The relationship between cut sets and affected population.

The current benchmark dataset contains:

| Cut set category | Number of results |
|---|---:|
| Single-link cut sets | 1,513 |
| Two-link cut sets | 1,700 |
| **Total** | **3,213** |

The WebGIS allows individual cut sets to be explored spatially, making it easier to understand which road combinations can produce network fragmentation.

### 6. Connected Component Analysis

After a disruption scenario is applied, connected-component analysis identifies the separate parts of the road network that remain connected.

This provides the basis for examining:

- Network fragmentation.
- Isolated network sections.
- Changes in connectivity.
- Population associated with disconnected components.

### 7. Population Impact Assessment

The project extends structural network analysis by incorporating population information.

For each relevant disruption scenario, population attributes are used to estimate the population associated with affected or disconnected network components.

This introduces a human-impact perspective into road-network criticality assessment.

**Important:** Population cut-off values are graph-based estimates. They do not represent observed evacuation numbers, confirmed inaccessible residents or a complete door-to-door accessibility assessment.

---

## Interactive WebGIS

The frontend provides a geographic interface for exploring the network and its analytical outputs.

The current application includes four principal analysis views:

| View | Purpose |
|---|---|
| Network | Explore the Bonn road network. |
| Criticality | Visualize structurally important road links. |
| Vulnerability | Explore network vulnerability and disruption impacts. |
| Cut Sets | Investigate single-link and two-link disconnection scenarios. |

The interface connects the spatial representation of roads with the results generated by the backend algorithms.

---

## Technology Stack

| Component | Technologies |
|---|---|
| Frontend | React, Vite, JavaScript |
| Mapping | OpenLayers, Mapbox |
| Backend | Python, FastAPI |
| Network analysis | NetworkX |
| Geospatial processing | GeoPandas, Shapely |
| Data exchange | REST API, JSON, CSV |
| Testing | pytest |
| Version control | Git, GitHub |

### Architecture

The project follows a modular full-stack architecture:

1. **Data layer:** Road-network and population datasets.
2. **Algorithm layer:** Graph preparation, critical-link analysis, spanning trees and minimal cut sets.
3. **Backend layer:** FastAPI endpoints for serving network summaries and analysis results.
4. **Frontend layer:** React-based WebGIS for interactive spatial exploration.

---

## Project Structure

```text
RoadResilience-AI/
│
├── backend/
│   └── app/
│       ├── algorithms/
│       │   ├── __init__.py
│       │   ├── analyze_bonn_network.py
│       │   ├── analyze_bonn_short_cycles.py
│       │   ├── benchmark_bonn_cut_sets.py
│       │   ├── cut_sets.py
│       │   ├── graph_utils.py
│       │   ├── prepare_bonn_network.py
│       │   └── short_cycles.py
│       │
│       └── main.py
│
├── data/
│   ├── algorithm_baseline/
│   └── road_edge_mapping.csv
│
├── docs/
│   ├── overview_1.png
│   ├── bonn_criticality_2026-12-20.png
│   ├── bonn_vulnerability_2026-12-20.png
│   ├── bonn_cutsets_cutset_329_2026-12-20.png
│   └── bonn_cutsets_cutset_2115_2026-12-20.png
│
├── frontend/
│   ├── src/
│   ├── package.json
│   └── .env.example
│
├── tests/
│   ├── test_cut_sets.py
│   ├── test_cut_sets_bruteforce.py
│   ├── test_cut_sets_production.py
│   ├── test_graph_utils.py
│   └── test_short_cycles.py
│
├── requirements.txt
├── validate_road_algorithms.py
├── .gitignore
└── README.md
```

---

## Getting Started

### Requirements

- Python 3.10 or later (use a version compatible with the installed project dependencies).
- Node.js and npm.
- Git.
- A Mapbox access token for frontend functionality that requires Mapbox.

### 1. Clone the Repository

```bash
git clone https://github.com/areej12345io/road-network-criticality-webgis.git

cd road-network-criticality-webgis
```

### 2. Set Up the Backend

Create a virtual environment:

```bash
python -m venv .venv
```

Activate it on Windows:

```powershell
.\.venv\Scripts\Activate.ps1
```

Install the Python dependencies:

```bash
pip install -r requirements.txt
```

Start the FastAPI application:

```bash
cd backend/app
python -m uvicorn main:app --reload
```

The backend should be available at:

```text
http://127.0.0.1:8000
```

Interactive API documentation:

```text
http://127.0.0.1:8000/docs
```

### 3. Set Up the Frontend

Open a second terminal and navigate to the frontend:

```bash
cd frontend
```

Install dependencies:

```bash
npm install
```

Create a local environment file from the example:

```powershell
Copy-Item .env.example .env
```

Add your own Mapbox token to the environment file if required:

```env
VITE_MAPBOX_TOKEN=your_mapbox_access_token
```

Start the development server:

```bash
npm run dev
```

The Vite development server will display the local application URL in the terminal.

**Security:** Never commit your `.env` file or expose private access tokens in the repository.

---

## API Endpoints

The backend exposes REST endpoints for accessing network information and analytical results.

| Endpoint | Description |
|---|---|
| `GET /health` | Backend health check. |
| `GET /api/network/summary` | Network statistics. |
| `GET /api/analysis/summary` | Summary of available analysis results. |
| `GET /api/analysis/roads` | Road-network features. |
| `GET /api/analysis/criticality` | Critical-link analysis. |
| `GET /api/analysis/vulnerability` | Network vulnerability results. |
| `GET /api/analysis/cut-sets` | Minimal cut set results. |
| `GET /api/analysis/cut-sets/{cut_set_id}` | Details of an individual cut set. |

---

## Data Availability

The GitHub repository contains the application source code, selected baseline analytical outputs and documentation.

The complete Bonn road graph and all generated analysis datasets are not included in the repository.

To reproduce the complete analysis, the corresponding input network and required output files must be made available locally.

Examples of expected analysis inputs include:

- Prepared Bonn road-network graph.
- Population-enhanced network attributes.
- Critical-link and bridge-road results.
- Minimum spanning tree results.
- Minimal cut set results.
- Road-edge mapping data.
- Vulnerability and population-impact outputs.

The backend requires its configured input files to be present at the expected locations before all analysis endpoints can return complete results.

---

## Testing and Validation

The project includes automated tests for important graph-analysis components.

The test suite covers:

- Graph utility functions.
- Minimal cut set identification.
- Brute-force comparison of cut set results.
- Production cut set implementation.
- Short-cycle analysis.

Run the tests from the project root:

```bash
pytest tests/ -v
```

Additional validation scripts are included to support verification of the road-network algorithms.

---

## Research Background

The critical-link and network-breakup methodology draws on the following research:

Vodák, R., et al. (2019). *Research on critical links and network breakup in road networks.*

The implementation builds on graph-theoretic concepts and adapts the analysis to a population-enhanced road network for Bonn.

The project is also intended as a practical exploration of how network science and geospatial technologies can be combined in an interactive decision-support environment.

---

## Current Scope and Limitations

The current implementation is a research and development platform.

Some important limitations should be considered:

- Population impact depends on the quality and spatial representation of population attributes.
- A graph-based disconnection does not automatically imply that a real-world location is completely inaccessible.
- The current analysis does not fully model travel-time changes, traffic assignment, congestion or emergency response.
- Results depend on the topology and completeness of the underlying road network.
- Full reproduction requires datasets that are not distributed with the source repository.

These limitations provide opportunities for further research and development.

---

Implemented Feature
- Integrated an AI-assisted chatbot into the WebGIS to support interactive, question-based access to road-network analysis results, including network statistics, criticality, vulnerability, population impacts, and cut-set analysis.
  
Future Development
Planned extensions include:
- Integration of machine-learning methods for network vulnerability assessment.
- AI-assisted identification of high-risk road segments using predictive models.
- Scenario-based road disruption simulation.
- More detailed population accessibility analysis.
- Travel-time and alternative-route assessment.
- Additional interactive analysis and reporting tools.
- Integration of further geospatial and demographic datasets.
The immediate priority remains establishing and validating the graph-theoretic analysis and its integration with the WebGIS before introducing predictive AI components.

---

## Author

**Areej Fatima**

MSc Geodetic Engineering
University of Bonn, Germany

Background in Remote Sensing, GIS, WebGIS development, GNSS and geospatial data analysis.

- GitHub: https://github.com/areej12345io
- LinkedIn: https://linkedin.com/in/areej-fatima-98aa4b219

---

## Acknowledgements

This project was developed as part of academic work on advanced algorithms and road-network resilience.

OpenStreetMap contributors are acknowledged for their contributions to the underlying geographic road-network data, where applicable.

---

## License

No open-source license has been assigned yet. All rights remain with the author unless a license is added to the repository.
