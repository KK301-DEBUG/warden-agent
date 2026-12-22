from events import EventBus


def test_on_emit():
    bus, seen = EventBus(), []
    bus.on("x", seen.append)
    bus.emit("x", 1)
    assert seen == [1]
