from copy import deepcopy

import pytest

from deps import CycleError, build_order


def test_simple():
    assert build_order({"app": ["lib"], "lib": []}) == ["lib", "app"]


def test_empty():
    assert build_order({}) == []


def test_dependency_without_own_entry():
    assert build_order({"app": ["lib"]}) == ["lib", "app"]


def test_alphabetical_choice():
    assert build_order({"c": [], "a": [], "b": []}) == ["a", "b", "c"]
    # after "b", "a" becomes available and goes before "z"
    assert build_order({"z": [], "a": ["b"], "b": []}) == ["b", "a", "z"]
    # "a" has to wait for "y", but "x" is already free
    assert build_order({"a": ["y"], "x": [], "y": []}) == ["x", "y", "a"]


def test_diamond():
    assert build_order({"d": ["b", "c"], "b": ["a"], "c": ["a"]}) == ["a", "b", "c", "d"]


def test_duplicate_dependency():
    assert build_order({"b": ["a", "a"]}) == ["a", "b"]


@pytest.mark.parametrize("deps", [
    {"a": ["a"]},
    {"a": ["b"], "b": ["a"]},
    {"ok": [], "a": ["b"], "b": ["c"], "c": ["a"]},
])
def test_cycles(deps):
    with pytest.raises(CycleError):
        build_order(deps)


def test_long_chain():
    names = [f"p{i:04d}" for i in range(5000)]
    deps = {names[i + 1]: [names[i]] for i in range(4999)}
    assert build_order(deps) == names


def test_input_not_modified():
    deps = {"app": ["lib", "util"], "lib": ["util"]}
    before = deepcopy(deps)
    build_order(deps)
    assert deps == before
