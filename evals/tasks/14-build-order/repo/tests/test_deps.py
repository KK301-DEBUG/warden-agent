from deps import build_order


def test_simple():
    assert build_order({"app": ["lib"], "lib": []}) == ["lib", "app"]
