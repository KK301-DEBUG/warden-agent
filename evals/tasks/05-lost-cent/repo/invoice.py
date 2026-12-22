from money import format_cents, to_cents


def invoice_total(lines):
    """lines: list of (price, quantity)"""
    return format_cents(sum(to_cents(price) * qty for price, qty in lines))
