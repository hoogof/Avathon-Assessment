import numpy as np
import pandas as pd
from algorithms.greedy import allocate as allocate_greedy
from algorithms.hungarian import allocate as allocate_hungarian

SEED = 0
NUM_DEPOTS = 3
NUM_REQUESTS = 10
GRID_SIZE = 10
DEPOT_RESOURCE = 10
# Total depot supply (num_depots * DEPOT_RESOURCE) must exceed sum of request amounts.
SUPPLY_DEMAND_SLACK = 1
TIME_HORIZON = 100
MAX_TURNS = 5000
ALGORITHM = "hungarian"

rng = np.random.default_rng(SEED)

class Grid:
    def __init__(self, size):
        self.grid = [[Block() for i in range(size)] for j in range(size)]
        self.requests = []

class Block:
    def __init__(self):
        self.depot = None
        self.truck = None

class Truck:
    _next_id = 0

    def __init__(self, full, x, y):
        self.truck_id = Truck._next_id
        Truck._next_id += 1
        self.full = full
        self.x = x
        self.y = y
        self.destination = None
        self.resupply_target = None
        self.idle_turns = 0
        self.total_grids_travelled = 0
        self.grids_delivery_leg = 0
        self._open_dispatch_idx = None


class Depot:
    def __init__(self, x, y):
        self.resource = DEPOT_RESOURCE
        self.x = x
        self.y = y

class Request:
    def __init__(self, x, y, amount, time):
        self.x = x
        self.y = y
        self.amount = amount
        self.time = time

def _total_demand_for_capacity(total_capacity):
    """Sum of request units; strictly less than total depot supply when capacity > slack."""
    return max(0, total_capacity - SUPPLY_DEMAND_SLACK)


def generate_requests(city):
    """
    Build NUM_REQUESTS requests with random locations and times.
    Amounts sum to less than DEPOT_RESOURCE * NUM_DEPOTS (strict slack vs total supply).
    """
    size = len(city.grid)
    total_capacity = DEPOT_RESOURCE * NUM_DEPOTS
    total_demand = _total_demand_for_capacity(total_capacity)
    amounts = rng.multinomial(
        total_demand, np.ones(NUM_REQUESTS, dtype=float) / NUM_REQUESTS
    )
    requests = []
    for amount in amounts:
        x = int(rng.integers(0, size))
        y = int(rng.integers(0, size))
        t = int(rng.integers(0, TIME_HORIZON + 1))
        requests.append(Request(x, y, int(amount), t))
    city.requests = requests

def initialize_city(city):
    """
    Intializes city block based on random seed
    Adds depots based on num_depots
    """
    Truck._next_id = 0
    size = len(city.grid)
    positions = rng.choice(size * size, size=NUM_DEPOTS, replace=False)
    trucks = []
    depots = []
    for pos in positions:
        x, y = divmod(int(pos), size)
        city.grid[x][y].depot = Depot(x, y)
        city.grid[x][y].truck = Truck(full=True, x=x, y=y)
        trucks.append(city.grid[x][y].truck)
        depots.append(city.grid[x][y].depot)
    return trucks, depots

def remove_depot(city, depot, depots):
    """
    Removes a depot once its resources hits 0
    """
    city.grid[depot.x][depot.y].depot = None
    if depot in depots:
        depots.remove(depot)

def nearest_depot(depots, x, y):
    """
    Nearest depot with resources by Manhattan distance
    """
    best = None
    best_d = None
    for d in depots:
        if d.resource <= 0:
            continue
        dist = abs(d.x - x) + abs(d.y - y)
        if best_d is None or dist < best_d:
            best_d = dist
            best = (d.x, d.y)
    return best

def destination_goal(truck, depots):
    if truck.destination is None:
        return None
    if truck.destination == "depot":
        tx, ty = truck.x, truck.y
        if truck.resupply_target is not None:
            rx, ry = truck.resupply_target
            for d in depots:
                if d.x == rx and d.y == ry and d.resource > 0:
                    return truck.resupply_target
        n = nearest_depot(depots, tx, ty)
        truck.resupply_target = n
        return n
    req = truck.destination
    return (req.x, req.y)

def move_truck(truck, city, depots):
    """
    Grid movement logic implementation for trucks
    """
    goal = destination_goal(truck, depots)
    if goal is None:
        if truck.destination == "depot":
            truck.destination = None
            truck.resupply_target = None
        return
    gx, gy = goal
    tx, ty = truck.x, truck.y
    if (tx, ty) == (gx, gy):
        return
    nx, ny = tx, ty
    if tx < gx:
        nx += 1
    elif tx > gx:
        nx -= 1
    elif ty < gy:
        ny += 1
    elif ty > gy:
        ny -= 1
    city.grid[tx][ty].truck = None
    truck.x, truck.y = nx, ny
    city.grid[nx][ny].truck = truck
    truck.total_grids_travelled += 1
    if truck.destination not in (None, "depot"):
        truck.grids_delivery_leg += 1


def handle_arrivals(city, trucks, depots, assignment_log):
    """ Truck Resupply and Dropoff Logic """
    for truck in trucks:
        if truck.destination == "depot" and not truck.full:
            x, y = truck.x, truck.y
            depot = city.grid[x][y].depot
            if depot is not None and depot.resource > 0:
                depot.resource -= 1
                truck.full = True
                truck.destination = None
                truck.resupply_target = None
                if depot.resource <= 0:
                    remove_depot(city, depot, depots)
        elif truck.destination not in (None, "depot"):
            req = truck.destination
            if truck.x == req.x and truck.y == req.y and truck.full:
                if truck._open_dispatch_idx is not None and truck._open_dispatch_idx < len(
                    assignment_log
                ):
                    assignment_log[truck._open_dispatch_idx][
                        "grids_travelled_delivery_leg"
                    ] = truck.grids_delivery_leg
                req.amount -= 1
                truck.full = False
                truck.grids_delivery_leg = 0
                truck.destination = "depot"
                truck.resupply_target = nearest_depot(depots, truck.x, truck.y)
                truck._open_dispatch_idx = None
                if req.amount <= 0:
                    city.requests = [r for r in city.requests if r is not req]

    city.requests = [r for r in city.requests if r.amount > 0]


def run_algorithm(city, trucks, turn, algorithm):
    if algorithm == "hungarian":
        allocate_hungarian(city, trucks, turn)
    else:
        allocate_greedy(city, trucks, turn)


def simulation_should_continue(city, trucks):
    """True while there is pending demand or trucks still moving"""
    if any(r.amount > 0 for r in city.requests):
        return True
    if any(t.destination is not None for t in trucks):
        return True
    return False


def _classify_stop_reason(city, trucks, depots, turn, max_turns):
    """
    Explain why the run ended. Hitting max_turns with work left is usually
    resource starvation (no depots left, empty trucks, pending demand) or
    MAX_TURNS too low for a long-but-feasible schedule.
    """
    dem = sum(r.amount for r in city.requests)
    dep_left = len(depots)
    busy = any(t.destination is not None for t in trucks)

    if not simulation_should_continue(city, trucks):
        return "completed: all demand served and trucks idle"

    if turn < max_turns:
        return "unknown_should_not_happen"

    # Hit MAX_TURNS while work remains
    if dem > 0 and dep_left == 0 and not busy:
        return (
            "max_turns_resource_starvation: demand remains but all depots are gone; "
            "trucks are empty/idle and cannot resupply (assignment order burned stock "
            "before all deliveries; compare Hungarian vs greedy on the same seed)"
        )
    if dem > 0 and dep_left > 0:
        return (
            "max_turns_cap_with_stock_left: demand remains, depots still have stock "
            "(increase MAX_TURNS; simulation would eventually finish)"
        )
    if dem > 0 and busy:
        return (
            "max_turns_cap_while_busy: demand remains and trucks still en route "
            "(increase MAX_TURNS)"
        )
    if dem == 0 and busy:
        return "max_turns_cap_while_finishing_routes: no demand left but trucks moving"
    return "max_turns_unknown"


def _is_request_dest(dest):
    return dest is not None and dest != "depot"


def step_turn(city, trucks, depots, turn, algorithm, assignment_log):
    prev_dest = [t.destination for t in trucks]
    run_algorithm(city, trucks, turn, algorithm)
    for i, truck in enumerate(trucks):
        if prev_dest[i] is None and _is_request_dest(truck.destination):
            req = truck.destination
            dx, dy = truck.x, truck.y
            est = abs(dx - req.x) + abs(dy - req.y)
            truck.grids_delivery_leg = 0
            row = {
                "turn": turn,
                "truck_id": truck.truck_id,
                "depot_x": dx,
                "depot_y": dy,
                "request_x": req.x,
                "request_y": req.y,
                "request_time": req.time,
                "idle_turns_before_departure": truck.idle_turns,
                "grids_estimated_manhattan": est,
                "grids_travelled_delivery_leg": None,
                "total_grids_travelled_truck_so_far": truck.total_grids_travelled,
            }
            assignment_log.append(row)
            truck._open_dispatch_idx = len(assignment_log) - 1
            truck.idle_turns = 0
    for truck in trucks:
        if truck.destination is not None:
            move_truck(truck, city, depots)
    handle_arrivals(city, trucks, depots, assignment_log)
    for truck in trucks:
        if truck.destination is None and truck.full:
            truck.idle_turns += 1


def run_simulation(
    algorithm="greedy",
    seed=None,
    grid_size=None,
    num_depots=None,
    num_requests=None,
    max_turns=None,
):
    global rng
    if seed is not None:
        rng = np.random.default_rng(seed)
    gs = grid_size if grid_size is not None else GRID_SIZE
    nd = num_depots if num_depots is not None else NUM_DEPOTS
    nr = num_requests if num_requests is not None else NUM_REQUESTS
    mt = max_turns if max_turns is not None else MAX_TURNS

    city = Grid(gs)
    trucks, depots = initialize_city_with_params(city, nd)
    generate_requests_with_params(city, nr, nd)
    assignment_log = []
    turn = 0
    while turn < mt and simulation_should_continue(city, trucks):
        step_turn(city, trucks, depots, turn, algorithm, assignment_log)
        turn += 1

    df = pd.DataFrame(assignment_log)
    if not df.empty and "grids_travelled_delivery_leg" in df.columns:
        df["grids_travelled_delivery_leg"] = df["grids_travelled_delivery_leg"].astype(
            "Int64"
        )

    truck_summary = []
    for t in trucks:
        truck_summary.append(
            {
                "truck_id": t.truck_id,
                "total_grids_travelled": t.total_grids_travelled,
                "idle_turns_end": t.idle_turns,
            }
        )

    completed = turn < mt or not simulation_should_continue(city, trucks)
    if turn >= mt and simulation_should_continue(city, trucks):
        completed = False

    stop_reason = _classify_stop_reason(city, trucks, depots, turn, mt)

    return {
        "turns_used": turn,
        "completed": completed,
        "time_exceeded": not completed,
        "stop_reason": stop_reason,
        "assignment_df": df,
        "truck_metrics": pd.DataFrame(truck_summary),
        "algorithm": algorithm,
        "seed": seed if seed is not None else SEED,
        "grid_size": gs,
        "depots_final": [(d.x, d.y, d.resource) for d in depots],
        "requests_remaining": len(city.requests),
        "total_demand_remaining": sum(r.amount for r in city.requests),
    }


def initialize_city_with_params(city, num_depots):
    Truck._next_id = 0
    size = len(city.grid)
    positions = rng.choice(size * size, size=num_depots, replace=False)
    trucks = []
    depots = []
    for pos in positions:
        x, y = divmod(int(pos), size)
        city.grid[x][y].depot = Depot(x, y)
        city.grid[x][y].truck = Truck(full=True, x=x, y=y)
        trucks.append(city.grid[x][y].truck)
        depots.append(city.grid[x][y].depot)
    return trucks, depots


def generate_requests_with_params(city, num_requests, num_depots):
    size = len(city.grid)
    total_capacity = DEPOT_RESOURCE * num_depots
    total_demand = _total_demand_for_capacity(total_capacity)
    amounts = rng.multinomial(
        total_demand, np.ones(num_requests, dtype=float) / num_requests
    )
    requests = []
    for amount in amounts:
        x = int(rng.integers(0, size))
        y = int(rng.integers(0, size))
        t = int(rng.integers(0, TIME_HORIZON + 1))
        requests.append(Request(x, y, int(amount), t))
    city.requests = requests


def main():
    result = run_simulation(algorithm=ALGORITHM, seed=SEED)
    df = result["assignment_df"]
    print(result["turns_used"], "turns", "Complete" if result["completed"] else "TIME EXCEEDED")
    if not df.empty:
        print(df.head())
        print("Truck metrics:\n", result["truck_metrics"])


if __name__ == "__main__":
    main()
