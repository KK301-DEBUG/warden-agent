class Inventory:
    def __init__(self):
        self.items = {}

    def add(self, name, qty=1):
        self.items[name] = self.count(name) + qty

    def remove(self, name, qty=1):
        left = self.count(name) - qty
        if left < 0:
            raise ValueError(f"not enough {name}")
        if left:
            self.items[name] = left
        else:
            self.items.pop(name, None)

    def count(self, name):
        return self.items.get(name, 0)
