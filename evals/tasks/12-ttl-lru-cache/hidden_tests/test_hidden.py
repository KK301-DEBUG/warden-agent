import pytest

from cache import Cache


class Clock:
    now = 0

    def __call__(self):
        return self.now


@pytest.fixture
def clock():
    return Clock()


def test_get_refreshes_recency(clock):
    c = Cache(2, 100, clock)
    c.put("a", 1)
    c.put("b", 2)
    c.get("a")
    c.put("c", 3)
    assert (c.get("a"), c.get("b"), c.get("c")) == (1, None, 3)


def test_update_does_not_evict(clock):
    c = Cache(2, 100, clock)
    c.put("a", 1)
    c.put("b", 2)
    c.put("b", 20)
    assert (c.get("a"), c.get("b")) == (1, 20)


def test_update_refreshes_recency(clock):
    c = Cache(2, 100, clock)
    c.put("a", 1)
    c.put("b", 2)
    c.put("a", 10)
    c.put("c", 3)
    assert (c.get("a"), c.get("b"), c.get("c")) == (10, None, 3)


def test_expires_exactly_at_ttl(clock):
    c = Cache(2, 10, clock)
    c.put("a", 1)
    clock.now = 9
    assert c.get("a") == 1
    clock.now = 10
    assert c.get("a") is None


def test_get_does_not_extend_lifetime(clock):
    c = Cache(2, 10, clock)
    c.put("a", 1)
    clock.now = 6
    c.get("a")
    clock.now = 12
    assert c.get("a") is None


def test_put_restarts_lifetime(clock):
    c = Cache(2, 10, clock)
    c.put("a", 1)
    clock.now = 6
    c.put("a", 2)
    clock.now = 12
    assert c.get("a") == 2


def test_expired_dropped_before_live(clock):
    c = Cache(2, 10, clock)
    c.put("live", 1)
    c.put("dead", 2)
    clock.now = 5
    c.put("live", 1)      # lifetime restarted at 5
    c.get("dead")         # "dead" is now the most recently used
    clock.now = 11        # "dead" has expired, "live" has not
    c.put("new", 3)
    assert (c.get("live"), c.get("new"), c.get("dead")) == (1, 3, None)


def test_len_ignores_expired(clock):
    c = Cache(3, 10, clock)
    c.put("a", 1)
    clock.now = 5
    c.put("b", 2)
    assert len(c) == 2
    clock.now = 11
    assert len(c) == 1
