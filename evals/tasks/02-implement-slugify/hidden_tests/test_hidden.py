from textutils import slugify


def test_basic():
    assert slugify("Hello, World!") == "hello-world"


def test_spaces():
    assert slugify("  multiple   spaces  ") == "multiple-spaces"


def test_already_slug():
    assert slugify("Already-Slug") == "already-slug"


def test_numbers():
    assert slugify("Top 10 Tips") == "top-10-tips"


def test_empty():
    assert slugify("") == ""
