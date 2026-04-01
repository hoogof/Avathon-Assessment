# Resource Allocation Engine

Delivery-fleet simulation on a grid: **depots** hold resources, **trucks** pick up and deliver to **requests** (location, amount, time needed). Two allocation strategies are implemented: **greedy** (per-truck best request by `(time, distance)`) and **Hungarian** (batch optimal assignment of idle trucks to individual demand units).

## Setup

### Python backend

```bash
python -m venv .venv
.venv\Scripts\activate   # Windows
pip install -r requirements.txt
python main.py             # CLI simulation
python -m uvicorn api:app --reload --host 127.0.0.1 --port 8000
```

### React frontend

```bash
cd frontend
npm install
npm run dev
```

Open `http://localhost:5173`. The Vite dev server proxies `/api` to FastAPI on port 8000.

**Requirements:** Node.js for `npm`. No paid APIs: maps use **Leaflet** with `CRS.Simple` (flat grid), no tiles required.

## What’s in the repo

| Piece | Role |
|--------|------|
| `main.py` | Grid simulation, `run_simulation()`, **pandas** assignment log |
| `algorithms/greedy.py` | Greedy assignment |
| `algorithms/hungarian.py` | SciPy `linear_sum_assignment` on truck × **unit** jobs |
| `api.py` | FastAPI: `/api/simulate`, `/api/compare` |
| `frontend/` | React + Leaflet UI: side-by-side maps and metrics |
| `tests/` | Pytest smoke tests |

## Assignment log (DataFrame)

Each row is one **dispatch** from a depot cell to a request (when a truck receives a new delivery destination). Columns include:

- `turn`, `truck_id`, `depot_x`, `depot_y`, `request_x`, `request_y`, `request_time`
- `idle_turns_before_departure` — turns the truck waited idle (full, no job) before this dispatch
- `grids_estimated_manhattan` — Manhattan distance at assignment time
- `grids_travelled_delivery_leg` — actual grid steps on that delivery leg (filled when delivery completes)
- `total_grids_travelled_truck_so_far` — cumulative distance for that truck before this leg

End-state per truck: `truck_metrics` with `total_grids_travelled` and `idle_turns_end`.

### Why `MAX_TURNS` is sometimes hit (`stop_reason`)

**“The task is doable”** usually means total supply ≥ total demand (or Hungarian finishes on the same seed). That does **not** guarantee every algorithm or every run completes before the turn cap:

- **Greedy scheduling** can burn depot stock on “wrong” requests first, so all depots empty while demand remains — **resource starvation** even when global feasibility holds. Compare **Hungarian** on the same seed: if it completes, the instance was feasible; greedy failed on ordering, not on totals.
- **Turn cap too low** for the geometry: many long Manhattan trips need more turns than `MAX_TURNS` even with stock left (`max_turns_cap_with_stock_left`) or trucks still en route (`max_turns_cap_while_busy`). Raise `max_turns` in `run_simulation()`.

`run_simulation()` returns **`stop_reason`** explaining the outcome:

| Pattern | Meaning |
|--------|---------|
| `completed: all demand served...` | Normal finish. |
| `max_turns_resource_starvation: ...` | **Demand left, all depots empty, trucks idle.** Not a movement bug: resupplies used all depot stock before every unit was delivered. Greedy’s order can do this; Hungarian often still completes on the **same seed**. |
| `max_turns_cap_with_stock_left: ...` | Depots still have stock but the run hit the cap (raise `MAX_TURNS`). |
| `max_turns_cap_while_busy: ...` | Trucks still driving; cap too low for the schedule length. |

## Brief analysis (Greedy vs Hungarian)

- **Greedy** is fast and interpretable: each truck picks the best request by ordering **time** then **distance**, which avoids starving late-dated requests when depot capacity is tight.
- **Hungarian** minimizes **total** cost for the current batch of (truck, unit) pairs, so it can produce a different global pairing than greedy when several trucks and many units compete.
- They often finish in a similar number of **turns** on the same seed because movement and depot capacity dominate; differences show up in **total grid moves** and in **which** truck serves **which** unit in each batch.

## Tests

```bash
python -m pytest tests/ -q
```

## Constraints (PDF alignment)

- **Hard:** requests only assigned when `time <= turn`; trucks must be full and idle; depot stock decreases on resupply; depots removed at zero stock.
- **Soft:** minimize distance via assignment cost; Hungarian uses `time * 1000 + Manhattan` to prefer earlier due times.

## Assumptions

- Depots have a set number of resources, which can be depleted by trucks coming to resupply, therefore trucks that originate from one depot can resupply at other depots.
- Requests come up at different locations on the city grid and can occur at anytime within the TIME_HORIZON, meaning not all requests come in at once immediately.
- If a request is fulfilled before all trucks that are assigned to the location delivers its materials, then there is a chance for the location to be oversupplied.
