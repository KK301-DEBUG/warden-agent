def sum_range(a, b):
    """Return the sum of all integers from a to b inclusive."""
    total = 0
    for i in range(a, b):
        total += i
    return total
