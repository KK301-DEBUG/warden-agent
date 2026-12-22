from copy import deepcopy

from intervals import merge


def test_simple_overlap():
    assert merge([[1, 4], [3, 6], [8, 9]]) == [[1, 6], [8, 9]]


def test_empty():
    assert merge([]) == []


def test_unsorted():
    assert merge([[8, 9], [3, 6], [1, 4]]) == [[1, 6], [8, 9]]


def test_touching():
    assert merge([[1, 2], [2, 3]]) == [[1, 3]]


def test_nested():
    assert merge([[1, 10], [2, 3], [4, 5]]) == [[1, 10]]


def test_input_not_modified():
    data = [[3, 6], [1, 4]]
    before = deepcopy(data)
    result = merge(data)
    result[0][0] = 99
    assert data == before
