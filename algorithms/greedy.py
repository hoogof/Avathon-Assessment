def allocate(city, trucks, turn):
    idle = [t for t in trucks if t.destination is None and t.full]
    pending = [r for r in city.requests if r.amount > 0 and r.time <= turn]

    """ No allocations required since no req / no trucks idle"""
    if not idle or not pending:
        return
    
    """ 
    Greedily finds the closest request for each idle truck
    Closest defined first by time issued, then distance
    """
    for truck in idle:
        best_r = None
        best_key = None
        for r in pending:
            dist = abs(truck.x - r.x) + abs(truck.y - r.y)
            key = (r.time, dist)
            if best_key is None or key < best_key:
                best_key = key
                best_r = r
        if best_r is not None:
            truck.destination = best_r
