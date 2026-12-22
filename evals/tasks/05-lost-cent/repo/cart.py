from money import format_cents, to_cents


class Cart:
    def __init__(self):
        self.prices = []

    def add(self, price):
        self.prices.append(price)

    def total(self):
        return format_cents(sum(to_cents(p) for p in self.prices))
