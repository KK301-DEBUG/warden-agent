from intervals import merge


def test_simple_overlap():
    assert merge([[1, 4], [3, 6], [8, 9]]) == [[1, 6], [8, 9]]
