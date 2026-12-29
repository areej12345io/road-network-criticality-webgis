import { useCallback, useEffect, useMemo, useRef, useState } from "react";
import OlMap from "ol/Map";
import View from "ol/View";
import TileLayer from "ol/layer/Tile";
import VectorLayer from "ol/layer/Vector";
import XYZ from "ol/source/XYZ";
import VectorSource from "ol/source/Vector";
import GeoJSON from "ol/format/GeoJSON";
import { Style, Stroke, Fill } from "ol/style";
import CircleStyle from "ol/style/Circle";
import { createEmpty, extend, isEmpty } from "ol/extent";
import { fromLonLat } from "ol/proj";
import { getLength } from "ol/sphere";
import "ol/ol.css";
import "./App.css";
import Chatbot from "./components/Chatbot";

const MAPBOX_TOKEN = import.meta.env.VITE_MAPBOX_TOKEN;
const API = "http://127.0.0.1:8000";
const BONN = fromLonLat([7.0982, 50.7374]);

const BASEMAPS = {
  streets: {
    label: "Streets",
    style: "streets-v12",
    road: "#d9480f",
    casing: "#ffffff",
  },
  satellite: {
    label: "Satellite",
    style: "satellite-streets-v12",
    road: "#ffd43b",
    casing: "#161616",
  },
  dark: {
    label: "Dark",
    style: "dark-v11",
    road: "#ff922b",
    casing: "#0d1117",
  },
};

const CRITICALITY_COLORS = {
  "Very High": "#d9480f",
  High: "#f59f00",
  "Lower / Not Identified": "#2b8a3e",
};

/* value = exact class name stored in the data, label = button text */
const CRITICALITY_FILTERS = [
  ["All", "All"],
  ["Very High", "Very High"],
  ["High", "High"],
  ["Lower / Not Identified", "Lower"],
];

/* Cut-set colours */
const REMOVED_COLOR = "#e03131";
const SINGLE_COLOR = "#e03131";
const TWO_COLOR = "#f08c00";
const COMPONENT_COLORS = [
  "#1c7ed6", // component A (largest / main network)
  "#9c36b5", // component B
  "#0ca678", // component C
  "#f08c00", // component D
  "#e64980", // component E
  "#5c7cfa", // component F
];

const componentColor = (index) =>
  COMPONENT_COLORS[Number(index) % COMPONENT_COLORS.length];

const EMPTY_OVERLAY = {
  active: false,
  removed: new Set(),
  componentByRoad: new Map(),
};

const tiles = (style) =>
  new XYZ({
    url: `https://api.mapbox.com/styles/v1/mapbox/${style}/tiles/256/{z}/{x}/{y}?access_token=${MAPBOX_TOKEN}`,
    attributions: "© Mapbox © OpenStreetMap contributors",
    crossOrigin: "anonymous",
  });

const fmt = (n) =>
  typeof n === "number" && Number.isFinite(n)
    ? n.toLocaleString("en")
    : "—";

const fmtRound = (n) =>
  typeof n === "number" && Number.isFinite(n)
    ? Math.round(n).toLocaleString("en")
    : "—";

const fmtPercent = (n) =>
  typeof n === "number" && Number.isFinite(n)
    ? `${n.toFixed(3)}%`
    : "—";

/* Show numbers formatted, strings as-is, missing values as a dash. */
const fmtValue = (value) => {
  if (value === null || value === undefined || value === "") return "—";
  if (typeof value === "number") return fmt(value);
  return String(value);
};

const cleanName = (value) => {
  const text = Array.isArray(value) ? value.join(", ") : value;

  if (
    typeof text === "string" &&
    text.trim() !== "" &&
    !["nan", "none", "null"].includes(text.trim().toLowerCase())
  ) {
    return text.trim();
  }

  return "Unnamed road";
};

const roadName = (feature) => {
  const candidates = [
    feature.get("road_name"),
    feature.get("name"),
    feature.get("ref"),
  ];

  for (const candidate of candidates) {
    const name = cleanName(candidate);
    if (name !== "Unnamed road") return name;
  }

  return "Unnamed road";
};

/* Same format the backend uses: from-to-key. */
const roadIdOf = (feature) =>
  `${feature.get("analysis_from_node")}-${feature.get(
    "analysis_to_node"
  )}-${feature.get("analysis_edge_key")}`;

const getCriticalityColor = (value) =>
  CRITICALITY_COLORS[value] || "#8992a3";

const getVulnerabilityColor = (value, maximum) => {
  const ratio =
    maximum > 0 && Number.isFinite(value)
      ? Math.min(Math.max(value / maximum, 0), 1)
      : 0;

  if (ratio >= 0.65) return "#c92a2a";
  if (ratio >= 0.3) return "#e67700";
  return "#2b8a3e";
};

/* ---------- Style helpers (cached: 7,891 roads are restyled often) ---------- */

const lineStyleCache = new Map();

const lineStyle = (casingColor, casingWidth, color, width, zIndex = 0) => {
  const key = `${casingColor}|${casingWidth}|${color}|${width}|${zIndex}`;

  if (!lineStyleCache.has(key)) {
    lineStyleCache.set(key, [
      new Style({
        stroke: new Stroke({ color: casingColor, width: casingWidth }),
        zIndex,
      }),
      new Style({
        stroke: new Stroke({ color, width }),
        zIndex,
      }),
    ]);
  }

  return lineStyleCache.get(key);
};

const MUTED_STYLE = new Style({
  stroke: new Stroke({ color: "rgba(113, 128, 150, 0.45)", width: 1.2 }),
});

const REMOVED_STYLE = [
  new Style({
    stroke: new Stroke({ color: "rgba(224, 49, 49, 0.28)", width: 15 }),
    zIndex: 20,
  }),
  new Style({
    stroke: new Stroke({ color: "#ffffff", width: 8 }),
    zIndex: 21,
  }),
  new Style({
    stroke: new Stroke({ color: REMOVED_COLOR, width: 5 }),
    zIndex: 22,
  }),
];

const SELECTED_STYLE = lineStyle("#ffffff", 9, "#e03131", 5, 30);

const nodeStyleCache = new Map();

const nodeStyle = (feature) => {
  const index = Number(feature.get("component"));

  if (!nodeStyleCache.has(index)) {
    nodeStyleCache.set(
      index,
      new Style({
        image: new CircleStyle({
          radius: 5.5,
          fill: new Fill({ color: componentColor(index) }),
          stroke: new Stroke({ color: "#ffffff", width: 1.8 }),
        }),
        zIndex: 40,
      })
    );
  }

  return nodeStyleCache.get(index);
};

const cutSetType = (removedLinks) =>
  removedLinks === 1 ? "single" : removedLinks === 2 ? "two" : "other";

/* ---------- Export helpers ---------- */

const todayStamp = () => new Date().toISOString().slice(0, 10);

const csvCell = (value) => {
  if (value === null || value === undefined) return "";

  const text = Array.isArray(value) ? value.join(" | ") : String(value);

  return /[",\n\r]/.test(text)
    ? `"${text.replaceAll('"', '""')}"`
    : text;
};

const toCsv = (rows) =>
  rows.map((row) => row.map(csvCell).join(",")).join("\r\n");

const downloadBlob = (blob, filename) => {
  const url = URL.createObjectURL(blob);
  const link = document.createElement("a");

  link.href = url;
  link.download = filename;
  document.body.appendChild(link);
  link.click();
  link.remove();

  setTimeout(() => URL.revokeObjectURL(url), 1000);
};

/* BOM so Excel reads German street names (UTF-8) correctly. */
const downloadCsv = (rows, filename) =>
  downloadBlob(
    new Blob(["\ufeff", toCsv(rows)], {
      type: "text/csv;charset=utf-8",
    }),
    filename
  );

const Icon = ({ name }) => {
  const paths = {
    nodes: (
      <>
        <circle cx="6" cy="6" r="2.5" />
        <circle cx="18" cy="8" r="2.5" />
        <circle cx="9" cy="18" r="2.5" />
        <path d="M8 7l8 1M7 8l2 8M11 17l6-7" />
      </>
    ),
    roads: (
      <path d="M5 21L9 3M19 21L15 3M12 6v3M12 12v3M12 18v3" />
    ),
    people: (
      <>
        <circle cx="9" cy="8" r="3" />
        <path d="M3 20c0-3.3 2.7-6 6-6s6 2.7 6 6" />
        <path d="M16 5a3 3 0 010 6M18 14c2 .8 3 2.8 3 6" />
      </>
    ),
    length: (
      <>
        <path d="M3 17L17 3l4 4L7 21z" />
        <path d="M7 13l2 2M10 10l2 2M13 7l2 2" />
      </>
    ),
    pin: (
      <>
        <path d="M12 22s7-6.2 7-12a7 7 0 10-14 0c0 5.8 7 12 7 12z" />
        <circle cx="12" cy="10" r="2.5" />
      </>
    ),
    target: (
      <>
        <circle cx="12" cy="12" r="3" />
        <path d="M12 2v4M12 18v4M2 12h4M18 12h4" />
      </>
    ),
    bolt: <path d="M13 2L4 14h7l-1 8 9-12h-7z" />,
    download: (
      <>
        <path d="M12 3v12M7 10l5 5 5-5" />
        <path d="M4 20h16" />
      </>
    ),
    alert: (
      <>
        <path d="M12 3L2.5 20h19L12 3z" />
        <path d="M12 9v5M12 17h.01" />
      </>
    ),
  };

  return (
    <svg
      viewBox="0 0 24 24"
      width="20"
      height="20"
      fill="none"
      stroke="currentColor"
      strokeWidth="1.8"
      strokeLinecap="round"
      strokeLinejoin="round"
      aria-hidden="true"
    >
      {paths[name]}
    </svg>
  );
};

function App() {
  const mapElement = useRef(null);
  const mapObject = useRef(null);
  const baseLayer = useRef(null);
  const roadLayer = useRef(null);
  const nodeLayer = useRef(null);
  const selectedFeature = useRef(null);
  const basemapRef = useRef(BASEMAPS.streets);
  const modeRef = useRef("criticality");
  const filterRef = useRef("All");
  const maximumEfficiencyRef = useRef(0);

  /* Cut-set refs read by the OpenLayers style function */
  const cutSetMembershipRef = useRef({
    single: new Set(),
    two: new Set(),
  });
  const cutSetFilterRef = useRef("All");
  const cutSetOverlayRef = useRef(EMPTY_OVERLAY);
  const featureIndexRef = useRef(new Map());

  const [summary, setSummary] = useState(null);
  const [analysisSummary, setAnalysisSummary] = useState(null);
  const [criticalityData, setCriticalityData] = useState(null);
  const [topVulnerable, setTopVulnerable] = useState([]);
  const [roadCount, setRoadCount] = useState(0);

  const [loading, setLoading] = useState(true);
  const [error, setError] = useState("");
  const [basemapKey, setBasemapKey] = useState("streets");
  const [roadsVisible, setRoadsVisible] = useState(true);
  const [layerMode, setLayerMode] = useState("criticality");
  const [criticalityFilter, setCriticalityFilter] = useState("All");
  const [selected, setSelected] = useState(null);
  const [attempt, setAttempt] = useState(0);

  /* Cut-set state */
  const [cutSets, setCutSets] = useState([]);
  const [cutSetData, setCutSetData] = useState(null);
  const [cutSetWarning, setCutSetWarning] = useState("");
  const [cutSetFilter, setCutSetFilter] = useState("All");
  const [cutSetSearch, setCutSetSearch] = useState("");
  const [visibleRows, setVisibleRows] = useState(100);
  const [selectedCutSetId, setSelectedCutSetId] = useState(null);
  const [cutSetDetail, setCutSetDetail] = useState(null);
  const [detailLoading, setDetailLoading] = useState(false);
  const [detailError, setDetailError] = useState("");

  const createRoadStyle = useCallback((feature) => {
    const isSelected = selectedFeature.current === feature;
    const mode = modeRef.current;
    const basemap = basemapRef.current;

    const criticality = feature.get("criticality");
    const efficiency = Number(
      feature.get("efficiency_loss_percentage") || 0
    );

    let color = basemap.road;
    let width = mode === "network" ? 1.7 : 2.6;
    let zIndex = 0;

    if (mode === "criticality") {
      /* The criticality filter applies ONLY in Criticality mode. */
      if (
        filterRef.current !== "All" &&
        criticality !== filterRef.current
      ) {
        return null;
      }

      color = getCriticalityColor(criticality);
    } else if (mode === "vulnerability") {
      color = getVulnerabilityColor(
        efficiency,
        maximumEfficiencyRef.current
      );
    } else if (mode === "cutsets") {
      const id = roadIdOf(feature);
      const overlay = cutSetOverlayRef.current;

      if (overlay.active) {
        /* A cut set is selected: removed roads + component colours. */
        if (overlay.removed.has(id)) {
          return isSelected ? SELECTED_STYLE : REMOVED_STYLE;
        }

        const component = overlay.componentByRoad.get(id) ?? 0;

        color = componentColor(component);
        width = component === 0 ? 2.4 : 4;
        zIndex = component === 0 ? 0 : 5;
      } else {
        /* No selection: show roads that belong to cut sets. */
        const membership = cutSetMembershipRef.current;
        const isSingle = membership.single.has(id);
        const isTwo = membership.two.has(id);
        const typeFilter = cutSetFilterRef.current;

        const show =
          typeFilter === "single"
            ? isSingle
            : typeFilter === "two"
              ? isTwo
              : isSingle || isTwo;

        if (!show) {
          return isSelected ? SELECTED_STYLE : MUTED_STYLE;
        }

        color = isSingle ? SINGLE_COLOR : TWO_COLOR;
        width = 3.4;
        zIndex = 5;
      }
    }

    if (isSelected) return SELECTED_STYLE;

    return lineStyle(basemap.casing, 4, color, width, zIndex);
  }, []);

  /* Replace the cut-set overlay on the map with a backend result. */
  const applyCutSetOverlay = useCallback((detail) => {
    const nodeSource = nodeLayer.current?.getSource();
    nodeSource?.clear();

    if (!detail) {
      cutSetOverlayRef.current = EMPTY_OVERLAY;
      roadLayer.current?.changed();
      return;
    }

    const removed = new Set(detail.removed_roads.map((r) => r.road_id));
    const componentByRoad = new Map();

    Object.entries(detail.component_roads || {}).forEach(([index, ids]) => {
      ids.forEach((id) => componentByRoad.set(id, Number(index)));
    });

    cutSetOverlayRef.current = { active: true, removed, componentByRoad };

    const nodes = new GeoJSON().readFeatures(detail.disconnected_nodes, {
      dataProjection: "EPSG:4326",
      featureProjection: "EPSG:3857",
    });
    nodeSource?.addFeatures(nodes);

    roadLayer.current?.changed();

    /* Zoom to the removed roads and the disconnected nodes. */
    const extent = createEmpty();

    removed.forEach((id) => {
      const feature = featureIndexRef.current.get(id);
      const geometry = feature?.getGeometry();
      if (geometry) extend(extent, geometry.getExtent());
    });

    if (nodeSource && nodeSource.getFeatures().length > 0) {
      extend(extent, nodeSource.getExtent());
    }

    if (!isEmpty(extent)) {
      mapObject.current?.getView().fit(extent, {
        padding: [110, 110, 110, 270],
        maxZoom: 16,
        duration: 500,
      });
    }
  }, []);

  /* 1. Create the map once. */
  useEffect(() => {
    const base = new TileLayer({
      source: tiles(BASEMAPS.streets.style),
    });

    const roads = new VectorLayer({
      source: new VectorSource(),
      style: (feature) => createRoadStyle(feature),
    });

    const nodes = new VectorLayer({
      source: new VectorSource(),
      style: nodeStyle,
      zIndex: 50,
      visible: false,
    });

    const map = new OlMap({
      target: mapElement.current,
      layers: [base, roads, nodes],
      view: new View({
        center: BONN,
        zoom: 12,
      }),
      controls: [],
    });

    baseLayer.current = base;
    roadLayer.current = roads;
    nodeLayer.current = nodes;
    mapObject.current = map;

    map.on("pointermove", (event) => {
      map.getTargetElement().style.cursor = map.hasFeatureAtPixel(
        event.pixel,
        { layerFilter: (layer) => layer === roadLayer.current }
      )
        ? "pointer"
        : "";
    });

    map.on("singleclick", (event) => {
      const feature = map.forEachFeatureAtPixel(
        event.pixel,
        (found) => found,
        {
          hitTolerance: 6,
          layerFilter: (layer) => layer === roadLayer.current,
        }
      );

      selectedFeature.current = feature || null;
      roadLayer.current?.changed();

      if (!feature) {
        setSelected(null);
        return;
      }

      const properties = feature.getProperties();
      const geometry = feature.getGeometry();

      const length =
        Number(feature.get("road_length_m")) ||
        Number(feature.get("length")) ||
        (geometry
          ? getLength(geometry, { projection: "EPSG:3857" })
          : 0);

      const highway = feature.get("highway") || "Road";
      const type = Array.isArray(highway)
        ? highway.join(", ")
        : highway;

      setSelected({
        name: roadName(feature),
        type,
        length,
        criticality: feature.get("criticality"),
        isBridge:
          feature.get("is_single_link_bridge") ??
          feature.get("is_bridge") ??
          feature.get("bridge") ??
          false,
        efficiency: Number(feature.get("efficiency_loss_percentage")),
        populationCutOff: Number(
          feature.get("worst_case_people_cut_off")
        ),
        disconnectedPairs: Number(feature.get("disconnected_node_pairs")),
        vulnerabilityRank: feature.get("vulnerability_rank"),
        shortCycle: feature.get("short_cycle_exists"),
        properties,
      });
    });

    return () => {
      map.setTarget(undefined);
      mapObject.current = null;
    };
  }, [createRoadStyle]);

  /* 2. Load network and verified research-analysis data. */
  useEffect(() => {
    let cancelled = false;

    async function load() {
      try {
        setLoading(true);
        setError("");

        const [
          networkResponse,
          analysisResponse,
          analysisSummaryResponse,
          criticalityResponse,
        ] = await Promise.all([
          fetch(`${API}/api/network/summary`),
          fetch(`${API}/api/analysis/roads?limit=7891`),
          fetch(`${API}/api/analysis/summary`),
          fetch(`${API}/api/analysis/criticality`),
        ]);

        if (
          !networkResponse.ok ||
          !analysisResponse.ok ||
          !analysisSummaryResponse.ok ||
          !criticalityResponse.ok
        ) {
          throw new Error(
            "Could not retrieve all network and analysis data. Check the FastAPI endpoints."
          );
        }

        const [networkData, roadsData, analysisData, criticalityResult] =
          await Promise.all([
            networkResponse.json(),
            analysisResponse.json(),
            analysisSummaryResponse.json(),
            criticalityResponse.json(),
          ]);

        if (cancelled) return;

        setSummary(networkData);
        setAnalysisSummary(analysisData);
        setCriticalityData(criticalityResult);

        const features = new GeoJSON().readFeatures(roadsData, {
          dataProjection: "EPSG:4326",
          featureProjection: "EPSG:3857",
        });

        const source = roadLayer.current.getSource();
        source.clear();
        source.addFeatures(features);

        /* Index features by analysis-road id for fast lookup. */
        const index = new Map();
        features.forEach((feature) => index.set(roadIdOf(feature), feature));
        featureIndexRef.current = index;

        setRoadCount(features.length);

        const maxEfficiency = Math.max(
          0,
          ...features.map((feature) =>
            Number(feature.get("efficiency_loss_percentage") || 0)
          )
        );

        maximumEfficiencyRef.current = maxEfficiency;

        const ranked = [...features]
          .sort(
            (a, b) =>
              Number(b.get("efficiency_loss_percentage") || 0) -
              Number(a.get("efficiency_loss_percentage") || 0)
          )
          .slice(0, 10)
          .map((feature) => ({
            name: roadName(feature),
            efficiency: Number(
              feature.get("efficiency_loss_percentage") || 0
            ),
            criticality: feature.get("criticality"),
            population: Number(
              feature.get("worst_case_people_cut_off") || 0
            ),
            rank: feature.get("vulnerability_rank"),
          }));

        setTopVulnerable(ranked);
        setLoading(false);

        roadLayer.current.changed();

        if (features.length > 0) {
          mapObject.current.getView().fit(source.getExtent(), {
            padding: [65, 65, 65, 65],
            maxZoom: 15,
            duration: 500,
          });
        }
      } catch (err) {
        if (!cancelled) {
          setError(err.message);
          setLoading(false);
        }
      }
    }

    load();

    return () => {
      cancelled = true;
    };
  }, [attempt]);

  /* 2b. Load all cut-set records (IDs are resolved by the backend). */
  useEffect(() => {
    let cancelled = false;

    async function loadCutSets() {
      try {
        const response = await fetch(
          `${API}/api/analysis/cut-sets?limit=5000`
        );

        if (!response.ok) {
          throw new Error(`Cut-set API error: ${response.status}`);
        }

        const data = await response.json();

        const single = new Set();
        const two = new Set();

        const records = data.records.map((record) => {
          const removedLinks = Number(record.number_of_removed_links);

          (record.resolved_road_ids || []).forEach((id) => {
            if (removedLinks === 1) single.add(id);
            else if (removedLinks === 2) two.add(id);
          });

          return {
            ...record,
            cut_set_id: String(record.cut_set_id),
            removedLinks,
            type: cutSetType(removedLinks),
            peopleCutOff: Number(record.people_cut_off) || 0,
          };
        });

        /* Rank by people cut off (largest first). */
        records.sort(
          (a, b) =>
            b.peopleCutOff - a.peopleCutOff ||
            a.cut_set_id.localeCompare(b.cut_set_id, undefined, {
              numeric: true,
            })
        );
        records.forEach((record, index) => {
          record.rank = index + 1;
        });

        if (cancelled) return;

        cutSetMembershipRef.current = { single, two };

        setCutSets(records);
        setCutSetData({
          total: data.total_cut_sets,
          singleRecords: records.filter((r) => r.type === "single").length,
          twoRecords: records.filter((r) => r.type === "two").length,
          singleRoads: single.size,
          twoRoads: two.size,
        });

        setCutSetWarning(
          data.unresolved_edge_ids > 0
            ? `${data.unresolved_edge_ids} removed-edge IDs could not be matched to analysis roads (see backend log).`
            : ""
        );

        roadLayer.current?.changed();
      } catch (err) {
        console.error("Could not load cut-set analysis:", err);
        setCutSetWarning(err.message);
      }
    }

    loadCutSets();

    return () => {
      cancelled = true;
    };
  }, []);

  /* 2c. Load the real component membership of the selected cut set. */
  useEffect(() => {
    if (!selectedCutSetId) {
      setCutSetDetail(null);
      setDetailError("");
      setDetailLoading(false);
      applyCutSetOverlay(null);
      return undefined;
    }

    let cancelled = false;

    async function loadDetail() {
      try {
        setDetailLoading(true);
        setDetailError("");

        const response = await fetch(
          `${API}/api/analysis/cut-sets/${encodeURIComponent(
            selectedCutSetId
          )}`
        );

        if (!response.ok) {
          let message = `Cut-set detail error: ${response.status}`;

          try {
            const body = await response.json();
            if (body.detail) message = body.detail;
          } catch {
            /* keep default message */
          }

          throw new Error(message);
        }

        const detail = await response.json();

        if (cancelled) return;

        setCutSetDetail(detail);
        applyCutSetOverlay(detail);
      } catch (err) {
        if (!cancelled) {
          setDetailError(err.message);
          setCutSetDetail(null);
          applyCutSetOverlay(null);
        }
      } finally {
        if (!cancelled) setDetailLoading(false);
      }
    }

    loadDetail();

    return () => {
      cancelled = true;
    };
  }, [selectedCutSetId, applyCutSetOverlay]);

  /* 3. Basemap switching. */
  useEffect(() => {
    const basemap = BASEMAPS[basemapKey];
    basemapRef.current = basemap;
    baseLayer.current?.setSource(tiles(basemap.style));
    roadLayer.current?.changed();
  }, [basemapKey]);

  /* 4. Layer mode, criticality filter and cut-set filter. */
  useEffect(() => {
    modeRef.current = layerMode;
    nodeLayer.current?.setVisible(layerMode === "cutsets" && roadsVisible);
    roadLayer.current?.changed();
  }, [layerMode, roadsVisible]);

  useEffect(() => {
    filterRef.current = criticalityFilter;
    roadLayer.current?.changed();
  }, [criticalityFilter]);

  /* BUG FIX: this ref was never updated before, so the cut-set
     filter buttons had no effect on the map. */
  useEffect(() => {
    cutSetFilterRef.current = cutSetFilter;
    roadLayer.current?.changed();
  }, [cutSetFilter]);

  useEffect(() => {
    roadLayer.current?.setVisible(roadsVisible);
  }, [roadsVisible]);

  const zoomBy = (distance) => {
    const view = mapObject.current?.getView();
    if (!view) return;

    view.animate({
      zoom: view.getZoom() + distance,
      duration: 200,
    });
  };

  const fitNetwork = useCallback(() => {
    const source = roadLayer.current?.getSource();
    if (!source) return;

    if (source.getFeatures().length) {
      mapObject.current.getView().fit(source.getExtent(), {
        padding: [65, 65, 65, 65],
        maxZoom: 15,
        duration: 400,
      });
    } else {
      mapObject.current.getView().animate({
        center: BONN,
        zoom: 12,
        duration: 400,
      });
    }
  }, []);

  const selectedRecord = useMemo(
    () => cutSets.find((r) => r.cut_set_id === selectedCutSetId) || null,
    [cutSets, selectedCutSetId]
  );

  const filteredCutSets = useMemo(() => {
    const query = cutSetSearch.trim().toLowerCase();

    return cutSets.filter((record) => {
      if (cutSetFilter !== "All" && record.type !== cutSetFilter) {
        return false;
      }

      if (!query) return true;

      return `${record.cut_set_id} ${record.removed_edges}`
        .toLowerCase()
        .includes(query);
    });
  }, [cutSets, cutSetFilter, cutSetSearch]);

  const changeCutSetFilter = (value) => {
    setCutSetFilter(value);
    setVisibleRows(100);

    /* Drop a selection that the new filter would exclude. */
    if (
      selectedRecord &&
      value !== "All" &&
      selectedRecord.type !== value
    ) {
      setSelectedCutSetId(null);
    }
  };

  const selectCutSet = (id) => {
    setSelectedCutSetId(id);
    setLayerMode("cutsets");
  };

  /* ---------- Legend items (used by the legend and the PNG export) ---------- */

  const legendItems = (() => {
    if (layerMode === "criticality") {
      return [
        { color: "#d9480f", label: "Very High" },
        { color: "#f59f00", label: "High" },
        { color: "#2b8a3e", label: "Lower / Not Identified" },
        { color: "#e03131", label: "Selected" },
      ];
    }

    if (layerMode === "vulnerability") {
      return [
        { color: "#2b8a3e", label: "Lower loss" },
        { color: "#e67700", label: "Medium loss" },
        { color: "#c92a2a", label: "Higher loss" },
        { color: "#e03131", label: "Selected" },
      ];
    }

    if (layerMode === "cutsets") {
      if (cutSetDetail) {
        return [
          { color: REMOVED_COLOR, label: "Removed road(s)" },
          ...cutSetDetail.components.slice(0, 6).map((c) => ({
            color: componentColor(c.index),
            label: `Component ${c.label}${
              c.is_largest ? " (main network)" : ""
            }`,
          })),
          { color: "#6b7280", label: "Disconnected nodes", dot: true },
        ];
      }

      return [
        { color: SINGLE_COLOR, label: "Single-link" },
        { color: TWO_COLOR, label: "Two-link" },
        { color: "rgba(113,128,150,0.6)", label: "Other roads" },
      ];
    }

    return [
      { color: BASEMAPS[basemapKey].road, label: "Road network" },
      { color: "#e03131", label: "Selected" },
    ];
  })();

  /* ---------- Export: map as PNG ---------- */

  const exportMapPng = () => {
    const map = mapObject.current;
    if (!map) return;

    map.once("rendercomplete", () => {
      try {
        const [width, height] = map.getSize();
        const ratio = 2; // 2x resolution for sharper output
        const bannerHeight = 64;

        /* Banner text */
        let modeLabel = "Road network";

        if (layerMode === "criticality") {
          modeLabel =
            criticalityFilter === "All"
              ? "Criticality classes"
              : `Criticality: ${criticalityFilter}`;
        } else if (layerMode === "vulnerability") {
          modeLabel = "Efficiency-loss vulnerability";
        } else if (layerMode === "cutsets") {
          modeLabel = cutSetDetail
            ? `Cut set ${cutSetDetail.cut_set_id} · ${
                cutSetDetail.removed_roads.length
              } removed link(s) · ${
                cutSetDetail.components.length
              } components · ${fmt(
                cutSetDetail.computed.nodes_cut_off
              )} nodes · ${fmtRound(
                cutSetDetail.computed.people_cut_off
              )} people cut off`
            : `Cut sets: ${
                cutSetFilter === "All"
                  ? "all types"
                  : cutSetFilter === "single"
                    ? "single-link"
                    : "two-link"
              }`;
        }

        /* Footer legend layout (measured first to size the canvas) */
        const font = "12px Inter, 'Segoe UI', Arial, sans-serif";
        const measure = document.createElement("canvas").getContext("2d");
        measure.font = font;

        let x = 16;
        let row = 0;
        const layout = legendItems.map((item) => {
          const itemWidth = 20 + measure.measureText(item.label).width + 22;

          if (x + itemWidth > width - 16 && x > 16) {
            x = 16;
            row += 1;
          }

          const placed = { item, x, row };
          x += itemWidth;
          return placed;
        });

        const footerHeight = 18 + (row + 1) * 24 + 26;

        const out = document.createElement("canvas");
        out.width = width * ratio;
        out.height = (bannerHeight + height + footerHeight) * ratio;

        const ctx = out.getContext("2d");
        ctx.fillStyle = "#ffffff";
        ctx.fillRect(0, 0, out.width, out.height);

        /* Map layers (OpenLayers canvases) */
        map
          .getViewport()
          .querySelectorAll(".ol-layer canvas, canvas.ol-layer")
          .forEach((canvas) => {
            if (canvas.width <= 0) return;

            const opacity =
              canvas.parentNode.style.opacity || canvas.style.opacity;
            ctx.globalAlpha = opacity === "" ? 1 : Number(opacity);

            const transform = canvas.style.transform;
            const match =
              transform && transform.match(/^matrix\(([^(]*)\)$/);

            const m = match
              ? match[1].split(",").map(Number)
              : [
                  parseFloat(canvas.style.width) / canvas.width,
                  0,
                  0,
                  parseFloat(canvas.style.height) / canvas.height,
                  0,
                  0,
                ];

            ctx.setTransform(
              m[0] * ratio,
              m[1] * ratio,
              m[2] * ratio,
              m[3] * ratio,
              m[4] * ratio,
              m[5] * ratio + bannerHeight * ratio
            );

            const background = canvas.parentNode.style.backgroundColor;
            if (background) {
              ctx.fillStyle = background;
              ctx.fillRect(0, 0, canvas.width, canvas.height);
            }

            ctx.drawImage(canvas, 0, 0);
          });

        ctx.globalAlpha = 1;
        ctx.setTransform(ratio, 0, 0, ratio, 0, 0);

        /* Banner */
        ctx.fillStyle = "#12303b";
        ctx.fillRect(0, 0, width, bannerHeight);
        ctx.fillStyle = "#0f766e";
        ctx.fillRect(0, bannerHeight - 3, width, 3);

        ctx.textBaseline = "alphabetic";
        ctx.fillStyle = "#ffffff";
        ctx.font = "700 18px Inter, 'Segoe UI', Arial, sans-serif";
        ctx.fillText("RoadResilience AI · Bonn road network", 16, 27);
        ctx.fillStyle = "#a9c0c9";
        ctx.font = "12px Inter, 'Segoe UI', Arial, sans-serif";
        ctx.fillText(modeLabel, 16, 47);

        /* Footer with legend and attribution */
        const footerTop = bannerHeight + height;
        ctx.fillStyle = "#f4f7f8";
        ctx.fillRect(0, footerTop, width, footerHeight);
        ctx.fillStyle = "#dbe3e6";
        ctx.fillRect(0, footerTop, width, 1);

        ctx.font = font;
        layout.forEach(({ item, x: itemX, row: itemRow }) => {
          const centerY = footerTop + 20 + itemRow * 24;

          ctx.fillStyle = item.color;
          if (item.dot) {
            ctx.beginPath();
            ctx.arc(itemX + 7, centerY, 5.5, 0, Math.PI * 2);
            ctx.fill();
            ctx.lineWidth = 1.5;
            ctx.strokeStyle = "#ffffff";
            ctx.stroke();
          } else {
            ctx.fillRect(itemX, centerY - 3, 14, 6);
          }

          ctx.fillStyle = "#354d59";
          ctx.fillText(item.label, itemX + 20, centerY + 4);
        });

        ctx.fillStyle = "#8798a2";
        ctx.font = "10px Inter, 'Segoe UI', Arial, sans-serif";
        ctx.fillText(
          `Map data © OpenStreetMap contributors · © Mapbox · exported ${todayStamp()}`,
          16,
          footerTop + footerHeight - 10
        );

        const name = `bonn_${layerMode}${
          layerMode === "cutsets" && cutSetDetail
            ? `_cutset_${cutSetDetail.cut_set_id}`
            : ""
        }_${todayStamp()}.png`;

        out.toBlob((blob) => {
          if (!blob) {
            window.alert("The map image could not be created.");
            return;
          }

          downloadBlob(blob, name);
        }, "image/png");
      } catch (err) {
        console.error("PNG export failed:", err);
        window.alert(
          "The map could not be exported. If the basemap blocks image export, switch to another basemap and try again."
        );
      }
    });

    map.renderSync();
  };

  /* ---------- Export: filtered cut-set table as CSV ---------- */

  const exportCutSetTable = () => {
    const header = [
      "rank",
      "cut_set_id",
      "type",
      "number_of_removed_links",
      "removed_edges",
      "number_of_components",
      "component_sizes",
      "component_population",
      "people_cut_off",
      "percent_population_cut_off",
      "nodes_cut_off",
    ];

    const rows = filteredCutSets.map((record) => [
      record.rank,
      record.cut_set_id,
      record.type === "single"
        ? "Single-link"
        : record.type === "two"
          ? "Two-link"
          : `${record.removedLinks}-link`,
      record.removedLinks,
      record.removed_edges,
      record.number_of_components,
      record.component_sizes,
      record.component_population,
      record.people_cut_off,
      record.percent_population_cut_off,
      record.nodes_cut_off,
    ]);

    const suffix = `${cutSetFilter === "All" ? "all" : cutSetFilter}${
      cutSetSearch.trim() ? "_search" : ""
    }`;

    downloadCsv(
      [header, ...rows],
      `bonn_cut_sets_${suffix}_${todayStamp()}.csv`
    );
  };

  /* ---------- Export: selected cut set (full result) as CSV ---------- */

  const exportSelectedCutSet = () => {
    if (!cutSetDetail) return;

    const r = cutSetDetail.record;
    const v = cutSetDetail.verification;
    const computed = cutSetDetail.computed;
    const verified =
      v.component_count_match &&
      v.component_sizes_match &&
      v.people_cut_off_match;

    const rows = [
      ["RoadResilience AI - cut-set export"],
      ["Cut-set ID", cutSetDetail.cut_set_id],
      ["Exported", new Date().toISOString()],
      [],
      ["SUMMARY"],
      ["metric", "value"],
      ["Removed links", r.number_of_removed_links],
      ["Resulting components", r.number_of_components],
      ["Component sizes", r.component_sizes],
      ["Component population", r.component_population],
      ["People cut off (CSV)", r.people_cut_off],
      ["Percent population cut off (CSV)", r.percent_population_cut_off],
      ["Nodes cut off (CSV)", r.nodes_cut_off],
      ["Nodes outside main component (recomputed)", computed.nodes_cut_off],
      ["People outside main component (recomputed)", computed.people_cut_off],
      ["Graph check matches CSV", verified ? "yes" : "no"],
      [],
      ["REMOVED ROADS"],
      ["road_id", "road_name", "road_length_m"],
      ...cutSetDetail.removed_roads.map((road) => [
        road.road_id,
        cleanName(road.road_name),
        road.road_length_m,
      ]),
      [],
      ["COMPONENTS"],
      ["component", "is_main_network", "nodes", "population"],
      ...cutSetDetail.components.map((c) => [
        c.label,
        c.is_largest ? "yes" : "no",
        c.nodes,
        c.population,
      ]),
      [],
      ["DISCONNECTED NODES (outside the main component)"],
      ["node_id", "component", "population", "longitude", "latitude"],
      ...cutSetDetail.disconnected_nodes.features.map((feature) => [
        feature.properties.node_id,
        feature.properties.component_label,
        feature.properties.population,
        feature.geometry.coordinates[0],
        feature.geometry.coordinates[1],
      ]),
    ];

    downloadCsv(
      rows,
      `bonn_cut_set_${cutSetDetail.cut_set_id}_${todayStamp()}.csv`
    );
  };

  const popShare = summary?.total_nodes
    ? (summary.nodes_with_population / summary.total_nodes) * 100
    : 0;

  const criticalityClasses = criticalityData?.classes || [];

  const countForClass = (name) =>
    criticalityClasses.find((item) => item.criticality === name)
      ?.road_count || 0;

  const totalAnalysisRoads =
    analysisSummary?.total_analysis_roads || roadCount;

  return (
    <div className="app">
      <header className="topbar">
        <div className="brand">
          <div className="brand-icon">
            <Icon name="bolt" />
          </div>
          <div>
            <h1>RoadResilience</h1>
            <p>Road network analysis for Bonn</p>
          </div>
        </div>

        <div className="header-right">
          <span className="chip">
            <Icon name="pin" />
            Bonn, Germany
          </span>
          <span
            className={`chip status ${
              error ? "down" : loading ? "wait" : "up"
            }`}
          >
            <i />
            {error
              ? "Backend error"
              : loading
                ? "Loading analysis"
                : "Backend online"}
          </span>
        </div>
      </header>

      <main className="dashboard">
        <section className="intro">
          <h2>How resilient is Bonn’s road network?</h2>
          <p>
            Explore critical road links, network vulnerability, and
            potential population impacts using deterministic graph
            analysis.
          </p>
        </section>

        <section className="stats" aria-live="polite">
          <Stat
            icon="nodes"
            label="Intersections"
            value={fmt(summary?.total_nodes)}
          />
          <Stat
            icon="roads"
            label="Road segments"
            value={fmt(summary?.total_edges)}
          />
          <Stat
            icon="people"
            label="Population in graph"
            value={fmt(summary?.population_attribute_sum)}
          />
          <Stat
            icon="length"
            label="Network length"
            value={
              summary ? `${fmt(summary.total_edge_length_km)} km` : "—"
            }
          />
        </section>

        <section className="analysis-heading">
          <div>
            <h2>Critical link analysis</h2>
            <p>
              Research results across {fmt(totalAnalysisRoads)} analysed
              road segments.
            </p>
          </div>
          <span className="analysis-method">
            Deterministic graph analysis
          </span>
        </section>

        <section className="analysis-stats">
          <AnalysisStat
            label="Very High criticality"
            value={fmt(countForClass("Very High"))}
            color="#d9480f"
          />
          <AnalysisStat
            label="High criticality"
            value={fmt(countForClass("High"))}
            color="#f59f00"
          />
          <AnalysisStat
            label="Lower / Not Identified"
            value={fmt(countForClass("Lower / Not Identified"))}
            color="#2b8a3e"
          />
          <AnalysisStat
            label="Minimal cut-set records"
            value={fmt(analysisSummary?.cut_set_records)}
            color="#526581"
          />
        </section>

        <section className="analysis-metrics">
          <div className="metric">
            <span>Bridge roads</span>
            <strong>{fmt(analysisSummary?.bridge_roads)}</strong>
          </div>
          <div className="metric">
            <span>Roads in two-link cut sets</span>
            <strong>
              {fmt(analysisSummary?.roads_in_two_link_cut_sets)}
            </strong>
          </div>
          <div className="metric">
            <span>Roads with short cycles</span>
            <strong>{fmt(analysisSummary?.roads_with_short_cycles)}</strong>
          </div>
          <div className="metric">
            <span>Mean efficiency loss</span>
            <strong>
              {analysisSummary
                ? `${Number(
                    analysisSummary.mean_efficiency_loss_percentage
                  ).toFixed(4)}%`
                : "—"}
            </strong>
          </div>
          <div className="metric">
            <span>Maximum efficiency loss</span>
            <strong>
              {analysisSummary
                ? `${Number(
                    analysisSummary.maximum_efficiency_loss_percentage
                  ).toFixed(4)}%`
                : "—"}
            </strong>
          </div>
          <div className="metric">
            <span>Maximum population outside largest component</span>
            <strong>
              {fmt(analysisSummary?.maximum_worst_case_people_cut_off)}
            </strong>
          </div>
        </section>

        <section className="main-grid">
          <div className="map-panel">
            <div className="map-container">
              <div ref={mapElement} className="map" />

              <div className="map-toolbar map-toolbar-expanded">
                <div
                  className="segmented"
                  role="radiogroup"
                  aria-label="Basemap"
                >
                  {Object.entries(BASEMAPS).map(([key, basemap]) => (
                    <button
                      key={key}
                      role="radio"
                      aria-checked={basemapKey === key}
                      className={basemapKey === key ? "on" : ""}
                      onClick={() => setBasemapKey(key)}
                    >
                      {basemap.label}
                    </button>
                  ))}
                </div>

                <div className="toolbar-group">
                  <label className="toggle">
                    <input
                      type="checkbox"
                      checked={roadsVisible}
                      onChange={(event) =>
                        setRoadsVisible(event.target.checked)
                      }
                    />
                    <span className="track" aria-hidden="true" />
                    Roads
                  </label>

                  <button
                    className="toggle"
                    onClick={exportMapPng}
                    disabled={loading || Boolean(error)}
                    title="Download the current map view as a PNG image"
                  >
                    <Icon name="download" />
                    Map PNG
                  </button>
                </div>
              </div>

              <div className="layer-controls">
                <span className="control-label">Map layer</span>

                <div className="layer-buttons">
                  {[
                    ["network", "Network"],
                    ["criticality", "Criticality"],
                    ["vulnerability", "Vulnerability"],
                    ["cutsets", "Cut Sets"],
                  ].map(([value, label]) => (
                    <button
                      key={value}
                      className={layerMode === value ? "active" : ""}
                      onClick={() => setLayerMode(value)}
                    >
                      {label}
                    </button>
                  ))}
                </div>

                {/* Criticality filters (Criticality mode only) */}
                {layerMode === "criticality" && (
                  <div className="layer-subgroup">
                    <span className="control-label">Criticality class</span>

                    <div className="layer-buttons">
                      {CRITICALITY_FILTERS.map(([value, label]) => (
                        <button
                          key={value}
                          className={
                            criticalityFilter === value ? "active" : ""
                          }
                          onClick={() => setCriticalityFilter(value)}
                        >
                          {label}
                        </button>
                      ))}
                    </div>
                  </div>
                )}

                {/* Cut-set filters (Cut Sets mode only) */}
                {layerMode === "cutsets" && (
                  <div className="layer-subgroup">
                    <span className="control-label">Cut-set type</span>

                    <div className="layer-buttons">
                      {[
                        ["All", "All cut sets"],
                        ["single", "Single-link"],
                        ["two", "Two-link"],
                      ].map(([value, label]) => (
                        <button
                          key={value}
                          className={cutSetFilter === value ? "active" : ""}
                          onClick={() => changeCutSetFilter(value)}
                        >
                          {label}
                        </button>
                      ))}
                    </div>

                    {cutSetData && (
                      <div className="cutset-summary">
                        <span>
                          Records: <b>{fmt(cutSetData.total)}</b>
                        </span>
                        <span>
                          Single-link: <b>{fmt(cutSetData.singleRecords)}</b>{" "}
                          ({fmt(cutSetData.singleRoads)} roads)
                        </span>
                        <span>
                          Two-link: <b>{fmt(cutSetData.twoRecords)}</b> (
                          {fmt(cutSetData.twoRoads)} roads)
                        </span>
                      </div>
                    )}

                    {selectedCutSetId ? (
                      <button
                        className="mini-button"
                        onClick={() => setSelectedCutSetId(null)}
                      >
                        Clear selected cut set {selectedCutSetId}
                      </button>
                    ) : (
                      <p className="layer-note">
                        Pick a record in the cut-set explorer below the map
                        to see its disconnected components.
                      </p>
                    )}
                  </div>
                )}
              </div>

              <div className="zoom">
                <button onClick={() => zoomBy(1)} aria-label="Zoom in">
                  +
                </button>
                <button onClick={() => zoomBy(-1)} aria-label="Zoom out">
                  −
                </button>
                <button
                  onClick={fitNetwork}
                  aria-label="Fit network to view"
                  title="Fit network"
                >
                  <Icon name="target" />
                </button>
              </div>

              {loading && (
                <div className="map-message">
                  <span className="spinner" />
                  Loading Bonn research analysis…
                </div>
              )}

              {error && (
                <div className="map-message error">
                  <strong>{error}</strong>
                  <span>Check that FastAPI is running on {API}.</span>
                  <button onClick={() => setAttempt((value) => value + 1)}>
                    Try again
                  </button>
                </div>
              )}

              {!loading && !error && (
                <div className="map-counter">
                  {fmt(roadCount)} analysed road features
                </div>
              )}

              <div className="legend analysis-legend">
                {legendItems.map((item) => (
                  <LegendItem
                    key={item.label}
                    color={item.color}
                    label={item.label}
                    dot={item.dot}
                  />
                ))}
              </div>
            </div>
          </div>

          <aside className="side-panel">
            {layerMode === "cutsets" && (
              <section>
                <h3>
                  Selected cut set
                  {selectedCutSetId ? ` · ${selectedCutSetId}` : ""}
                </h3>
                <CutSetDetail
                  detail={cutSetDetail}
                  record={selectedRecord}
                  loading={detailLoading}
                  error={detailError}
                />
              </section>
            )}

            <section>
              <h3>Selected road</h3>

              {selected ? (
                <dl className="detail">
                  <dt>Name</dt>
                  <dd>{selected.name}</dd>

                  <dt>Type</dt>
                  <dd>{selected.type}</dd>

                  <dt>Length</dt>
                  <dd>{fmt(selected.length)} m</dd>

                  <dt>Criticality</dt>
                  <dd>
                    <span
                      className="criticality-tag"
                      style={{
                        background: `${getCriticalityColor(
                          selected.criticality
                        )}20`,
                        color: getCriticalityColor(selected.criticality),
                      }}
                    >
                      {selected.criticality || "Not classified"}
                    </span>
                  </dd>

                  <dt>Bridge</dt>
                  <dd>
                    {selected.isBridge === true ||
                    selected.isBridge === "True" ||
                    selected.isBridge === 1
                      ? "Yes"
                      : "No"}
                  </dd>

                  <dt>Efficiency loss</dt>
                  <dd>{fmtPercent(selected.efficiency)}</dd>

                  <dt>Population outside largest component</dt>
                  <dd>{fmt(selected.populationCutOff)}</dd>

                  <dt>Disconnected node pairs</dt>
                  <dd>{fmt(selected.disconnectedPairs)}</dd>

                  <dt>Vulnerability rank</dt>
                  <dd>{fmt(Number(selected.vulnerabilityRank))}</dd>

                  <dt>Short cycle</dt>
                  <dd>
                    {selected.shortCycle === true ||
                    selected.shortCycle === "True"
                      ? "Yes"
                      : "No"}
                  </dd>
                </dl>
              ) : (
                <p className="hint">
                  Click an analysed road on the map to inspect its
                  criticality, vulnerability, and network impact.
                </p>
              )}
            </section>

            <section>
              <h3>Criticality distribution</h3>

              <CriticalityBar
                label="Very High"
                count={countForClass("Very High")}
                total={totalAnalysisRoads}
                color="#d9480f"
              />
              <CriticalityBar
                label="High"
                count={countForClass("High")}
                total={totalAnalysisRoads}
                color="#f59f00"
              />
              <CriticalityBar
                label="Lower / Not Identified"
                count={countForClass("Lower / Not Identified")}
                total={totalAnalysisRoads}
                color="#2b8a3e"
              />
            </section>

            <section>
              <h3>Population coverage</h3>
              <div
                className="bar"
                role="img"
                aria-label={`${popShare.toFixed(
                  0
                )} percent of intersections have population data`}
              >
                <div style={{ width: `${popShare}%` }} />
              </div>
              <p className="bar-caption">
                <strong>{fmt(summary?.nodes_with_population)}</strong> of{" "}
                {fmt(summary?.total_nodes)} intersections carry population
                {summary && ` (${popShare.toFixed(0)}%)`}.
              </p>
            </section>

            <section>
              <h3>Network information</h3>
              <dl className="detail wide">
                <dt>Graph</dt>
                <dd>{summary?.graph_type ?? "—"}</dd>
                <dt>Directed</dt>
                <dd>
                  {summary ? (summary.directed ? "Yes" : "No") : "—"}
                </dd>
                <dt>CRS</dt>
                <dd>{summary?.crs ?? "—"}</dd>
                <dt>Without population</dt>
                <dd>{fmt(summary?.nodes_without_population)}</dd>
              </dl>
            </section>
          </aside>
        </section>

        {/* ---------------- Cut-set explorer ---------------- */}
        <section className="ranking-panel cutset-panel">
          <div className="ranking-heading">
            <div>
              <h2>Cut-set explorer</h2>
              <p>
                All minimal cut-set records, ranked by people cut off.
                Select a row to see the removed roads and the resulting
                disconnected components on the map.
              </p>
            </div>

            <div
              className="segmented"
              role="radiogroup"
              aria-label="Cut-set type"
            >
              {[
                ["All", "All"],
                ["single", "Single-link"],
                ["two", "Two-link"],
              ].map(([value, label]) => (
                <button
                  key={value}
                  role="radio"
                  aria-checked={cutSetFilter === value}
                  className={cutSetFilter === value ? "on" : ""}
                  onClick={() => changeCutSetFilter(value)}
                >
                  {label}
                </button>
              ))}
            </div>
          </div>

          {cutSetWarning && <p className="hint error-hint">{cutSetWarning}</p>}

          <div className="cutset-toolbar">
            <input
              className="cutset-search"
              type="search"
              placeholder="Search by cut-set ID or road ID…"
              value={cutSetSearch}
              onChange={(event) => {
                setCutSetSearch(event.target.value);
                setVisibleRows(100);
              }}
              aria-label="Search cut sets"
            />
            <div className="cutset-actions">
              <span className="cutset-count">
                {fmt(filteredCutSets.length)} of {fmt(cutSets.length)}{" "}
                records
              </span>

              <button
                className="export-button"
                onClick={exportCutSetTable}
                disabled={filteredCutSets.length === 0}
                title="Download the rows currently listed (respects filter and search)"
              >
                <Icon name="download" />
                Table (CSV)
              </button>

              <button
                className="export-button secondary"
                onClick={exportSelectedCutSet}
                disabled={!cutSetDetail}
                title={
                  cutSetDetail
                    ? "Download removed roads, components and disconnected nodes"
                    : "Select a cut set first"
                }
              >
                <Icon name="download" />
                Selected cut set (CSV)
              </button>
            </div>
          </div>

          {cutSets.length > 0 ? (
            <>
              <div className="ranking-table-wrap cutset-table-wrap">
                <table className="ranking-table cutset-table">
                  <thead>
                    <tr>
                      <th>Rank</th>
                      <th>Cut-set ID</th>
                      <th>Type</th>
                      <th>Removed roads</th>
                      <th>Components</th>
                      <th>People cut off</th>
                      <th>% population</th>
                      <th>Nodes cut off</th>
                    </tr>
                  </thead>
                  <tbody>
                    {filteredCutSets.slice(0, visibleRows).map((record) => (
                      <tr
                        key={record.cut_set_id}
                        className={
                          record.cut_set_id === selectedCutSetId
                            ? "row-selected"
                            : ""
                        }
                        onClick={() => selectCutSet(record.cut_set_id)}
                        tabIndex={0}
                        onKeyDown={(event) => {
                          if (event.key === "Enter") {
                            selectCutSet(record.cut_set_id);
                          }
                        }}
                      >
                        <td className="numeric">{fmt(record.rank)}</td>
                        <td className="numeric">{record.cut_set_id}</td>
                        <td>
                          <span className={`type-badge ${record.type}`}>
                            {record.type === "single"
                              ? "Single-link"
                              : record.type === "two"
                                ? "Two-link"
                                : `${record.removedLinks}-link`}
                          </span>
                        </td>
                        <td
                          className="road-cell"
                          title={record.removed_edges}
                        >
                          {String(record.removed_edges || "").replaceAll(
                            "|",
                            " + "
                          )}
                        </td>
                        <td className="numeric">
                          {fmtValue(record.number_of_components)}
                        </td>
                        <td className="numeric">
                          {fmtRound(record.peopleCutOff)}
                        </td>
                        <td className="numeric">
                          {fmtPercent(
                            Number(record.percent_population_cut_off)
                          )}
                        </td>
                        <td className="numeric">
                          {fmtValue(record.nodes_cut_off)}
                        </td>
                      </tr>
                    ))}

                    {filteredCutSets.length === 0 && (
                      <tr>
                        <td colSpan={8}>No cut sets match this filter.</td>
                      </tr>
                    )}
                  </tbody>
                </table>
              </div>

              {visibleRows < filteredCutSets.length && (
                <button
                  className="mini-button show-more"
                  onClick={() => setVisibleRows((n) => n + 200)}
                >
                  Show more ({fmt(filteredCutSets.length - visibleRows)}{" "}
                  remaining)
                </button>
              )}
            </>
          ) : (
            <p className="hint">Cut-set records will appear when loaded.</p>
          )}
        </section>

        <section className="ranking-panel">
          <div className="ranking-heading">
            <div>
              <h2>Most vulnerable road segments</h2>
              <p>
                Top 10 roads by efficiency loss, calculated from the
                loaded analysis-road dataset.
              </p>
            </div>
            <span>Efficiency-loss ranking</span>
          </div>

          {topVulnerable.length > 0 ? (
            <div className="ranking-table-wrap">
              <table className="ranking-table">
                <thead>
                  <tr>
                    <th>Position</th>
                    <th>Road</th>
                    <th>Criticality</th>
                    <th>Efficiency loss</th>
                    <th>Population outside largest component</th>
                    <th>Original rank</th>
                  </tr>
                </thead>
                <tbody>
                  {topVulnerable.map((road, index) => (
                    <tr key={`${road.name}-${index}`}>
                      <td>{index + 1}</td>
                      <td>{road.name}</td>
                      <td>
                        <span
                          className="criticality-tag"
                          style={{
                            background: `${getCriticalityColor(
                              road.criticality
                            )}20`,
                            color: getCriticalityColor(road.criticality),
                          }}
                        >
                          {road.criticality || "Not classified"}
                        </span>
                      </td>
                      <td className="numeric">
                        {fmtPercent(road.efficiency)}
                      </td>
                      <td className="numeric">{fmt(road.population)}</td>
                      <td className="numeric">{fmt(Number(road.rank))}</td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          ) : (
            <p className="hint">
              Vulnerability ranking will appear when analysis data is loaded.
            </p>
          )}
        </section>

        <footer className="footer">
          <span>RoadResilience AI · Bonn, Germany</span>
          <span>Map data © OpenStreetMap contributors · © Mapbox</span>
        </footer>
      </main>
      <Chatbot />

    </div>
  );
}

function CutSetDetail({ detail, record, loading, error }) {
  if (loading) {
    return <p className="hint">Computing components from the graph…</p>;
  }

  if (error) {
    return <p className="hint error-hint">{error}</p>;
  }

  if (!detail || !record) {
    return (
      <p className="hint">
        Select a record in the cut-set explorer below the map. The map will
        show the removed roads in red and each resulting component in its
        own colour.
      </p>
    );
  }

  const r = detail.record;
  const links = Number(r.number_of_removed_links);
  const v = detail.verification;
  const verified =
    v.component_count_match &&
    v.component_sizes_match &&
    v.people_cut_off_match;
  const computed = detail.computed;
  const main = detail.components[0];

  return (
    <div className="cutset-detail">
      <p className="cutset-explainer">
        Removing {links === 1 ? "this road" : `these ${links} roads`}{" "}
        {links > 1 && <strong>at the same time </strong>}splits the network
        into <strong>{fmt(detail.components.length)} components</strong>.{" "}
        <strong>{fmt(computed.nodes_cut_off)} nodes</strong> and{" "}
        <strong>{fmtRound(computed.people_cut_off)} people</strong> are
        outside the main network (component {main?.label}).
      </p>

      <h4 className="sub-heading">Removed roads</h4>
      <ul className="removed-list">
        {detail.removed_roads.map((road) => (
          <li key={road.road_id}>
            <span className="swatch" style={{ background: REMOVED_COLOR }} />
            <div>
              <strong>{cleanName(road.road_name)}</strong>
              <code>{road.road_id}</code>
            </div>
          </li>
        ))}
      </ul>

      <h4 className="sub-heading">Disconnected network components</h4>
      <table className="mini-table">
        <thead>
          <tr>
            <th>Component</th>
            <th>Nodes</th>
            <th>Population</th>
          </tr>
        </thead>
        <tbody>
          {detail.components.map((c) => (
            <tr key={c.index}>
              <td>
                <span
                  className="swatch"
                  style={{ background: componentColor(c.index) }}
                />
                {c.label}
                {c.is_largest ? " (main)" : ""}
              </td>
              <td className="numeric">{fmt(c.nodes)}</td>
              <td className="numeric">{fmtRound(c.population)}</td>
            </tr>
          ))}
        </tbody>
      </table>

      <h4 className="sub-heading">Impact (research results)</h4>
      <dl className="detail wide">
        <dt>Removed links</dt>
        <dd>{fmt(links)}</dd>
        <dt>Components</dt>
        <dd>{fmtValue(r.number_of_components)}</dd>
        <dt>Component sizes</dt>
        <dd>{fmtValue(r.component_sizes)}</dd>
        <dt>Component population</dt>
        <dd>{fmtValue(r.component_population)}</dd>
        <dt>People cut off</dt>
        <dd>{fmtRound(Number(r.people_cut_off))}</dd>
        <dt>Population cut off</dt>
        <dd>{fmtPercent(Number(r.percent_population_cut_off))}</dd>
        <dt>Nodes cut off</dt>
        <dd>{fmtValue(r.nodes_cut_off)}</dd>
      </dl>

      <div className={`verify ${verified ? "ok" : "warn"}`}>
        {verified ? (
          <>
            Graph check passed: the components recomputed from the Bonn
            graph match the CSV (sizes, count and people cut off).
          </>
        ) : (
          <>
            Graph check differs from the CSV. CSV sizes:{" "}
            {v.csv_component_sizes.join(", ") || "—"}; recomputed sizes:{" "}
            {v.computed_component_sizes.join(", ")}. Components before any
            removal: {fmt(v.baseline_components_before_removal)}.
          </>
        )}
      </div>
    </div>
  );
}

function Stat({ icon, label, value }) {
  return (
    <div className="stat">
      <div className="stat-icon">
        <Icon name={icon} />
      </div>
      <div>
        <strong>{value}</strong>
        <span>{label}</span>
      </div>
    </div>
  );
}

function AnalysisStat({ label, value, color }) {
  return (
    <div className="analysis-stat">
      <span className="analysis-stat-marker" style={{ background: color }} />
      <div>
        <strong>{value}</strong>
        <span>{label}</span>
      </div>
    </div>
  );
}

function LegendItem({ color, label, dot = false }) {
  return (
    <span className="legend-item">
      <i className={dot ? "dot" : ""} style={{ background: color }} />
      {label}
    </span>
  );
}

function CriticalityBar({ label, count, total, color }) {
  const percentage = total > 0 ? (count / total) * 100 : 0;

  return (
    <div className="criticality-bar">
      <div className="criticality-bar-label">
        <span>{label}</span>
        <strong>
          {fmt(count)} ({percentage.toFixed(1)}%)
        </strong>
      </div>
      <div className="criticality-track">
        <div
          style={{
            width: `${percentage}%`,
            background: color,
          }}
        />
      </div>
    </div>
  );
}

export default App;