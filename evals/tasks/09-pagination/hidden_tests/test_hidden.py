import pytest

from articles import list_articles
from paginate import paginate


def make(n):
    return [{"title": f"t{i}", "date": f"2024-01-{i:02d}"} for i in range(1, n + 1)]


def test_first_page_has_newest():
    r = list_articles(make(7))
    assert r["items"] == ["t7", "t6", "t5"]
    assert (r["page"], r["pages"], r["next"]) == (1, 3, 2)


def test_partial_last_page():
    r = list_articles(make(7), page=3)
    assert r["items"] == ["t1"]
    assert r["next"] is None


def test_exact_multiple():
    r = list_articles(make(6), page=2)
    assert r["items"] == ["t3", "t2", "t1"]
    assert (r["pages"], r["next"]) == (2, None)


def test_empty():
    r = paginate([], 1, 10)
    assert (r["items"], r["pages"], r["next"]) == ([], 0, None)


def test_past_the_end():
    r = paginate([1, 2], 5, 2)
    assert (r["items"], r["next"]) == ([], None)


@pytest.mark.parametrize("page", [0, -1])
def test_invalid_page(page):
    with pytest.raises(ValueError):
        paginate([1, 2, 3], page, 2)
