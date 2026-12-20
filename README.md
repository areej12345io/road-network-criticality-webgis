# RoadResilience AI

**Road network criticality and population vulnerability WebGIS for Bonn, Germany.**

An interactive dashboard that identifies the road links whose failure would disconnect parts of Bonn's street network, and shows how many people would be cut off. It combines a FastAPI/NetworkX backend with a React/OpenLayers map frontend, and implements the deterministic critical-link method of Vodák et al. (2019).

![Dashboard overview](docs/screenshots/01-dashboard-overview.png)

## Features

- **Four map modes:** Network, Criticality, Vulnerability and Cut Sets.
- **Criticality classification** of 7,891 analysed roads (Very High, High, Lower / Not Identified) with class filters.
- **Vulnerability analysis** by network efficiency loss, with a ranked table of the most vulnerable roads.
- **Cut-set explorer:** browse all 3,213 minimal cut sets (single-link and two-link), search by ID, and rank by people cut off.
- **Disconnection visualization:** select a cut set to see the removed roads in red, each resulting network component in its own color, and the disconnected nodes as markers. Components are recomputed from the real graph topology, not inferred from summary numbers.
- **Built-in verification:** the recomputed component count, sizes and people cut off are compared against the research CSV and reported in the side panel.
- **Exports:** download the map as a PNG (with title banner and legend), the filtered cut-set table as CSV, or the full result of one cut set as CSV.

## Screenshots

| Criticality map | Cut-set explorer |
| --- | --- |
| ![Criticality](docs/screenshots/02-criticality-map.png) | ![Explorer](docs/screenshots/03-cutset-explorer.png) |

| Single-link cut set | Two-link cut set |
| --- | --- |
| ![Single-link](docs/screenshots/04-single-link-cutset.png) | ![Two-link](docs/screenshots/05-two-link-cutset.png) |

## The study network

| | |
| --- | --- |
| Nodes | 5,820 |
| Directed edges | 13,775 |
| Undirected analysis roads | 7,891 |
| Population | 321,413 |
| Minimal cut sets | 3,213 (1,513 single-link, 1,700 two-link) |

The network is directed in its original form, but the research analysis uses undirected road connectivity. Component calculations in this project follow the same undirected assumption.

## Tech stack

- **Frontend:** React, Vite, OpenLayers
- **Backend:** Python, FastAPI
- **Network analysis:** NetworkX, pandas, Shapely
- **Basemaps:** Mapbox (requires a free access token)

## Project structure

```
RoadResilience-AI/
├── backend/
│   └── app/
│       └── main.py          # FastAPI app and analysis endpoints
├── frontend/
│   ├── src/
│   │   ├── App.jsx
│   │   └── App.css
│   └── .env.example
├── data/
│   └── road_edge_mapping.csv
├── docs/
│   └── screenshots/
├── requirements.txt
└── README.md
```

Adjust the tree above if your folders differ.

## Getting started

### 1. Backend

```bash
python -m venv .venv
source .venv/bin/activate        # Windows: .venv\Scripts\activate
pip install -r requirements.txt

cd backend/app
uvicorn main:app --reload
```

The API runs at `http://127.0.0.1:8000`. On start-up it validates the data files and prints checks such as `Unresolved removed-edge IDs: 0`.

### 2. Frontend

```bash
cd frontend
cp .env.example .env             # then add your Mapbox token
npm install
npm run dev
```

Open the URL Vite prints (usually `http://localhost:5173`).

## Data

The analysis data is **not included in this repository** by default (the network graph is a large pickle file). The backend expects these files, located relative to the project root as set in `main.py`:

| File | Purpose |
| --- | --- |
| `street_network_data_w_population/bonn_streets.pkl` | Bonn road graph (NetworkX `MultiDiGraph`) with node population |
| `street_network_data/bonn_results/critical_link_results/Critical_Link_Classification.csv` | Criticality classification |
| `street_network_data/bonn_results/network_vulnerability_results/Network_Vulnerability_Results_Complete.csv` | Efficiency-loss results |
| `street_network_data/bonn_results/paper_algorithm_results/Road_Ranking_Population.csv` | Population ranking |
| `street_network_data/bonn_results/cut_set_results/Minimal_Cut_Set_Results.csv` | Minimal cut sets |
| `data/road_edge_mapping.csv` | Analysis-road to original-graph mapping |

> **Security note:** the graph is loaded with Python's `pickle`. Only load pickle files you created or trust.

## API

| Endpoint | Description |
| --- | --- |
| `GET /health` | Service and data status |
| `GET /api/network/summary` | Network statistics |
| `GET /api/analysis/summary` | Criticality and vulnerability summary |
| `GET /api/analysis/roads` | Analysed roads as GeoJSON |
| `GET /api/analysis/criticality` | Criticality class counts |
| `GET /api/analysis/vulnerability` | Roads ranked by efficiency loss |
| `GET /api/analysis/cut-sets` | All cut-set records with resolved road IDs |
| `GET /api/analysis/cut-sets/{cut_set_id}` | Real component membership, disconnected nodes and verification for one cut set |

Interactive docs are available at `http://127.0.0.1:8000/docs`.

## Method

The critical-link analysis follows:

> Vodák, R., et al. (2019). *A deterministic approach for rapid identification of the critical links in networks.* PLOS ONE 14(7): e0219658.

Single-link and two-link minimal cut sets are identified, and for each one the road links are removed together before connected components are recalculated on the undirected network.

## Acknowledgements and attribution

- Road network data © [OpenStreetMap contributors](https://www.openstreetmap.org/copyright) (ODbL).
- Basemap tiles © Mapbox.

## License

Add your license here (for example MIT) and include a `LICENSE` file.
