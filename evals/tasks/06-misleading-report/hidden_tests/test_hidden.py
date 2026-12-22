from report import compare, summary
from stats import median


def test_summary():
    assert summary([1, 2, 3, 4]) == "mean: 2.5, median: 2.5"


def test_root_cause_fixed_in_stats():
    assert median([4, 1, 3, 2]) == 2.5
    assert compare([1, 2, 3, 4], [1, 2]) == 1.0


def test_odd_is_plain_element():
    assert summary([3, 1, 2]) == "mean: 2.0, median: 2"


def test_empty():
    assert median([]) is None
    assert summary([]) == "mean: None, median: None"


def test_input_not_reordered():
    values = [3, 1, 2]
    median(values)
    assert values == [3, 1, 2]
