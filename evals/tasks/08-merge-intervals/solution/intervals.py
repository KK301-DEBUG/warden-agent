def merge(intervals):
    """Merge overlapping [start, end] intervals.

    - input may be in any order and may be empty
    - intervals that only touch are merged: [1, 2] and [2, 3] -> [1, 3]
    - an interval may lie completely inside another one
    - returns a new sorted list of lists; the input is not modified
    """
    result = []
    for start, end in sorted(intervals):
        if result and start <= result[-1][1]:
            result[-1][1] = max(result[-1][1], end)
        else:
            result.append([start, end])
    return result
