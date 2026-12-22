from stats import mean, median


def summary(values):
    return f"mean: {mean(values)}, median: {median(values)}"


def compare(a, b):
    """Difference between the medians of two samples."""
    return median(a) - median(b)
