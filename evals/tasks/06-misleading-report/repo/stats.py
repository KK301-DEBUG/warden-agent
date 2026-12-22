def mean(values):
    return sum(values) / len(values) if values else None


def median(values):
    ordered = sorted(values)
    return ordered[len(ordered) // 2]
