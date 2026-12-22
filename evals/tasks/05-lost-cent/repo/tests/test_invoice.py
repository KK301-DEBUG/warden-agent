from invoice import invoice_total


def test_whole_prices():
    assert invoice_total([("10.00", 2), ("5.50", 1)]) == "25.50"
