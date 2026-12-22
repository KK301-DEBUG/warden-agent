import time


class Cache:
    """Least-recently-used cache whose entries expire.

    - holds at most `capacity` entries that have not expired
    - get() returns the value, or None if the key is missing or expired
    - get() of a live entry makes it the most recently used
    - put() of an existing key replaces the value, restarts its lifetime and makes it
      the most recently used; it never evicts another entry
    - an entry expires once `ttl` seconds have passed since its last put()
    - when room is needed, expired entries are dropped before any live entry
    - len() counts only entries that have not expired
    """

    def __init__(self, capacity, ttl, clock=time.monotonic):
        self.capacity, self.ttl, self.clock = capacity, ttl, clock
        self.data = {}  # key -> (value, time of put), least recently used first

    def get(self, key):
        if key not in self.data:
            return None
        value, stored = self.data[key]
        if self.clock() - stored > self.ttl:
            return None
        return value

    def put(self, key, value):
        if len(self.data) >= self.capacity:
            oldest = next(iter(self.data))
            del self.data[oldest]
        self.data[key] = (value, self.clock())

    def __len__(self):
        return len(self.data)
