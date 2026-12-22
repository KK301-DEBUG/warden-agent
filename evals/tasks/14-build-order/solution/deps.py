import heapq


class CycleError(Exception):
    pass


def build_order(deps):
    """Return every package in an order where dependencies come first (Kahn's algorithm)."""
    waiting = {p: set(ds) for p, ds in deps.items()}
    for ds in deps.values():
        for d in ds:
            waiting.setdefault(d, set())
    dependents = {p: [] for p in waiting}
    for p, ds in waiting.items():
        for d in ds:
            dependents[d].append(p)

    ready = [p for p, ds in waiting.items() if not ds]
    heapq.heapify(ready)
    order = []
    while ready:
        package = heapq.heappop(ready)
        order.append(package)
        for p in dependents[package]:
            waiting[p].discard(package)
            if not waiting[p]:
                heapq.heappush(ready, p)
    if len(order) != len(waiting):
        raise CycleError("dependency cycle")
    return order
