import numpy as np


def allocate(city, trucks, turn):
    try:
        from scipy.optimize import linear_sum_assignment
    except ImportError:
        from .greedy import allocate as greedy_allocate

        greedy_allocate(city, trucks, turn)
        return

    idle = [t for t in trucks if t.destination is None and t.full]
    pending = [
        r
        for r in city.requests
        if r.amount > 0 and r.time <= turn
    ]
    if not idle or not pending:
        return

    # One column per undelivered unit (same Request can appear many times).
    unit_jobs = []
    for r in pending:
        for _ in range(r.amount):
            unit_jobs.append(r)

    time_weight = 1000
    n_i, n_j = len(idle), len(unit_jobs)
    cost = np.zeros((n_i, n_j), dtype=float)
    for i, t in enumerate(idle):
        for j, r in enumerate(unit_jobs):
            dist = abs(t.x - r.x) + abs(t.y - r.y)
            cost[i, j] = r.time * time_weight + dist

    row_ind, col_ind = linear_sum_assignment(cost)
    for i, j in zip(row_ind, col_ind):
        idle[i].destination = unit_jobs[j]
