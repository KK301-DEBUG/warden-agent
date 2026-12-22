from cart import Cart
from invoice import invoice_total
from money import to_cents


def test_invoice():
    assert invoice_total([("19.99", 1)]) == "19.99"
    assert invoice_total([("19.99", 3), ("0.01", 1)]) == "59.98"


def test_cart_uses_the_same_fix():
    cart = Cart()
    cart.add("19.99")
    cart.add("1.15")
    assert cart.total() == "21.14"


def test_every_price_up_to_100():
    for cents in range(10_000):
        assert to_cents(f"{cents // 100}.{cents % 100:02d}") == cents


def test_short_forms():
    assert to_cents("5") == 500
    assert to_cents("5.5") == 550
