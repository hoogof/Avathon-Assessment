import numpy as np

import main as sim


def test_run_simulation_completes_greedy():
    r = sim.run_simulation(algorithm="greedy", seed=42, grid_size=10, max_turns=5000)
    assert r["turns_used"] > 0
    assert "assignment_df" in r
    assert r["completed"] in (True, False)


def test_assignment_df_has_columns():
    r = sim.run_simulation(algorithm="greedy", seed=0, num_requests=5, num_depots=2)
    df = r["assignment_df"]
    if not df.empty:
        assert "turn" in df.columns
        assert "idle_turns_before_departure" in df.columns
        assert "grids_travelled_delivery_leg" in df.columns


def test_depot_supply_exceeds_initial_demand():
    """num_depots * DEPOT_RESOURCE > sum(request amounts) at generation."""
    city = sim.Grid(10)
    sim.rng = np.random.default_rng(7)
    sim.generate_requests_with_params(city, num_requests=8, num_depots=3)
    supply = sim.DEPOT_RESOURCE * 3
    demand = sum(r.amount for r in city.requests)
    assert supply > demand
