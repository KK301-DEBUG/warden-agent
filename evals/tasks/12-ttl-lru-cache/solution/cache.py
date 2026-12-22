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

    def _drop_expired(self):
        now = self.clock()
        self.data = {k: v for k, v in self.data.items() if now - v[1] < self.ttl}

    def get(self, key):
        self._drop_expired()
        if key not in self.data:
            return None
        self.data[key] = self.data.pop(key)  # move to the end
        return self.data[key][0]

    def put(self, key, value):
        self._drop_expired()
        self.data.pop(key, None)
        if len(self.data) >= self.capacity:
            del self.data[next(iter(self.data))]
        self.data[key] = (value, self.clock())

    def __len__(self):
        self._drop_expired()
        return len(self.data)
