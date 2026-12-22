import pytest

from inventory import Inventory


def test_add_accumulates():
    inv = Inventory()
    inv.add("apple", 2)
    inv.add("apple", 3)
    assert inv.count("apple") == 5


def test_unknown_is_zero():
    assert Inventory().count("ghost") == 0


def test_remove_too_many():
    inv = Inventory()
    inv.add("apple", 1)
    with pytest.raises(ValueError):
        inv.remove("apple", 2)


def test_remove_to_zero_deletes():
    inv = Inventory()
    inv.add("apple", 2)
    inv.remove("apple", 2)
    assert "apple" not in inv.items
    assert inv.count("apple") == 0
