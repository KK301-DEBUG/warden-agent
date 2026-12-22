from notes import Note


def test_notes_do_not_share_tags():
    a, b = Note("a"), Note("b")
    a.add_tag("x")
    assert a.tags == ["x"]
    assert b.tags == []


def test_caller_list_is_not_changed():
    mine = ["x"]
    n = Note("a", mine)
    n.add_tag("y")
    assert n.tags == ["x", "y"]
    assert mine == ["x"]


def test_no_duplicates():
    n = Note("a", ["x"])
    n.add_tag("x")
    assert n.tags == ["x"]
