import { useCallback, useEffect, useMemo, useState } from "react";
import {
  MapContainer,
  CircleMarker,
  Polyline,
  Popup,
  Tooltip,
  useMap,
} from "react-leaflet";
import L from "leaflet";
import "leaflet/dist/leaflet.css";
import "./App.css";

const CELL = 52;

function toLatLng(x, y, gridSize) {
  const lat = (gridSize - 1 - y) * CELL + CELL / 2;
  const lng = x * CELL + CELL / 2;
  return [lat, lng];
}

function App() {
  const [seed, setSeed] = useState(0);
  const [gridSize, setGridSize] = useState(10);
  const [numDepots, setNumDepots] = useState(3);
  const [numRequests, setNumRequests] = useState(10);
  const [maxTurns, setMaxTurns] = useState(5000);
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState(null);
  const [compare, setCompare] = useState(null);

  const runCompare = useCallback(async () => {
    setLoading(true);
    setError(null);
    try {
      const res = await fetch("/api/compare", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({
          seed,
          grid_size: gridSize,
          num_depots: numDepots,
          num_requests: numRequests,
          max_turns: maxTurns,
          algorithm: "greedy",
        }),
      });
      if (!res.ok) throw new Error(await res.text());
      setCompare(await res.json());
    } catch (e) {
      setError(e.message || String(e));
    } finally {
      setLoading(false);
    }
  }, [seed, gridSize, numDepots, numRequests, maxTurns]);

  return (
    <div className="app">
      <header className="header">
        <h1>Delivery fleet allocation</h1>
        <p className="subtitle">
          Greedy vs Hungarian (Kuhn–Munkres) on a grid. Trucks leave depots for requests;
          metrics and routes come from the simulation log.
        </p>
      </header>

      <section className="controls">
        <label>
          Seed
          <input
            type="number"
            value={seed}
            onChange={(e) => setSeed(Number(e.target.value))}
          />
        </label>
        <label>
          Grid size
          <input
            type="number"
            min={4}
            max={50}
            value={gridSize}
            onChange={(e) => setGridSize(Number(e.target.value))}
          />
        </label>
        <label>
          Depots
          <input
            type="number"
            min={1}
            max={20}
            value={numDepots}
            onChange={(e) => setNumDepots(Number(e.target.value))}
          />
        </label>
        <label>
          Request count
          <input
            type="number"
            min={1}
            max={50}
            value={numRequests}
            onChange={(e) => setNumRequests(Number(e.target.value))}
          />
        </label>
        <label>
          Max turns
          <input
            type="number"
            min={10}
            value={maxTurns}
            onChange={(e) => setMaxTurns(Number(e.target.value))}
          />
        </label>
        <button type="button" onClick={runCompare} disabled={loading}>
          {loading ? "Running…" : "Run both algorithms"}
        </button>
      </section>

      {error && <div className="error">{error}</div>}

      {compare && (
        <div className="compare">
          <MetricCards data={compare} />
          <div className="maps">
            <MapPanel title="Greedy" result={compare.greedy} gridSize={compare.grid_size} seed={compare.seed} />
            <MapPanel
              title="Hungarian"
              result={compare.hungarian}
              gridSize={compare.grid_size}
              seed={compare.seed}
            />
          </div>
          <Tables result={compare.greedy} label="Greedy — assignment log (sample)" />
          <Tables result={compare.hungarian} label="Hungarian — assignment log (sample)" />
        </div>
      )}
    </div>
  );
}

function MetricCards({ data }) {
  const g = data.greedy;
  const h = data.hungarian;
  return (
    <div className="metrics">
      <div className="card">
        <h3>Greedy</h3>
        <ul>
          <li>Turns: {g.turns_used}</li>
          <li>Completed: {g.completed ? "yes" : "no"}</li>
          <li>Time cap hit: {g.time_exceeded ? "yes" : "no"}</li>
          <li>Total grid moves (all trucks): {g.total_grids}</li>
          <li>Dispatches logged: {g.assignments?.length ?? 0}</li>
        </ul>
      </div>
      <div className="card">
        <h3>Hungarian</h3>
        <ul>
          <li>Turns: {h.turns_used}</li>
          <li>Completed: {h.completed ? "yes" : "no"}</li>
          <li>Time cap hit: {h.time_exceeded ? "yes" : "no"}</li>
          <li>Total grid moves (all trucks): {h.total_grids}</li>
          <li>Dispatches logged: {h.assignments?.length ?? 0}</li>
        </ul>
      </div>
      <div className="card insight">
        <h3>Decision explanation</h3>
        <p>
          Greedy assigns each idle truck to the best request by (time, distance). Hungarian
          minimizes total weighted cost for the batch of truck→unit pairs. With the same seed,
          compare turns to completion and total distance travelled.
        </p>
      </div>
    </div>
  );
}

function FitBounds({ bounds }) {
  const map = useMap();
  useEffect(() => {
    map.fitBounds(bounds);
  }, [map, bounds]);
  return null;
}

function MapPanel({ title, result, gridSize, seed }) {
  const bounds = useMemo(
    () => [
      [0, 0],
      [gridSize * CELL, gridSize * CELL],
    ],
    [gridSize]
  );
  const assignments = result.assignments || [];
  const lines = useMemo(() => {
    const out = [];
    for (const a of assignments) {
      if (
        a.depot_x == null ||
        a.request_x == null ||
        a.grids_travelled_delivery_leg == null
      ) {
        continue;
      }
      const p0 = toLatLng(a.depot_x, a.depot_y, gridSize);
      const p1 = toLatLng(a.request_x, a.request_y, gridSize);
      out.push({ key: `${a.turn}-${a.truck_id}-${a.request_x}-${a.request_y}`, p0, p1, a });
    }
    return out;
  }, [assignments, gridSize]);

  const depots = useMemo(() => {
    const pts = {};
    for (const a of assignments) {
      const k = `${a.depot_x},${a.depot_y}`;
      pts[k] = { x: a.depot_x, y: a.depot_y };
    }
    return Object.values(pts);
  }, [assignments]);

  const requests = useMemo(() => {
    const pts = {};
    for (const a of assignments) {
      const k = `${a.request_x},${a.request_y}`;
      pts[k] = { x: a.request_x, y: a.request_y };
    }
    return Object.values(pts);
  }, [assignments]);

  return (
    <div className="map-panel">
      <h2>
        {title} <span className="muted">seed {seed}</span>
      </h2>
      <MapContainer
        crs={L.CRS.Simple}
        bounds={bounds}
        maxBounds={bounds}
        style={{ height: 420, width: "100%", background: "#1a2332" }}
        zoomSnap={0.25}
      >
        <FitBounds bounds={bounds} />
        {lines.map(({ key, p0, p1, a }) => (
          <Polyline
            key={key}
            positions={[p0, p1]}
            pathOptions={{ color: "#58a6ff", weight: 2, opacity: 0.65 }}
          >
            <Tooltip direction="top" offset={[0, -6]}>
              T{a.turn} truck {a.truck_id} · idle {a.idle_turns_before_departure} · leg grids{" "}
              {a.grids_travelled_delivery_leg}
            </Tooltip>
          </Polyline>
        ))}
        {depots.map((d, i) => (
          <CircleMarker
            key={`d-${i}`}
            center={toLatLng(d.x, d.y, gridSize)}
            radius={9}
            pathOptions={{ color: "#3fb950", fillColor: "#238636", fillOpacity: 0.9 }}
          >
            <Popup>Depot ({d.x},{d.y})</Popup>
          </CircleMarker>
        ))}
        {requests.map((r, i) => (
          <CircleMarker
            key={`r-${i}`}
            center={toLatLng(r.x, r.y, gridSize)}
            radius={7}
            pathOptions={{ color: "#d29922", fillColor: "#9e6a03", fillOpacity: 0.85 }}
          >
            <Popup>Request ({r.x},{r.y})</Popup>
          </CircleMarker>
        ))}
      </MapContainer>
    </div>
  );
}

function Tables({ result, label }) {
  const rows = (result.assignments || []).slice(0, 25);
  const tm = result.truck_metrics || [];
  return (
    <div className="tables">
      <h3>{label}</h3>
      <div className="table-wrap">
        <table>
          <thead>
            <tr>
              <th>turn</th>
              <th>truck</th>
              <th>depot</th>
              <th>request</th>
              <th>idle turns</th>
              <th>est. dist</th>
              <th>leg grids</th>
              <th>total grids (truck)</th>
            </tr>
          </thead>
          <tbody>
            {rows.map((r, i) => (
              <tr key={i}>
                <td>{r.turn}</td>
                <td>{r.truck_id}</td>
                <td>
                  ({r.depot_x},{r.depot_y})
                </td>
                <td>
                  ({r.request_x},{r.request_y})
                </td>
                <td>{r.idle_turns_before_departure}</td>
                <td>{r.grids_estimated_manhattan}</td>
                <td>{r.grids_travelled_delivery_leg ?? "—"}</td>
                <td>{r.total_grids_travelled_truck_so_far}</td>
              </tr>
            ))}
          </tbody>
        </table>
      </div>
      <h4>Truck totals</h4>
      <div className="table-wrap">
        <table>
          <thead>
            <tr>
              <th>truck_id</th>
              <th>total_grids_travelled</th>
              <th>idle_turns (end)</th>
            </tr>
          </thead>
          <tbody>
            {tm.map((t) => (
              <tr key={t.truck_id}>
                <td>{t.truck_id}</td>
                <td>{t.total_grids_travelled}</td>
                <td>{t.idle_turns_end}</td>
              </tr>
            ))}
          </tbody>
        </table>
      </div>
    </div>
  );
}

export default App;
