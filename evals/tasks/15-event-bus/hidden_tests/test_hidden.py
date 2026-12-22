from events import EventBus


def test_order_and_args():
    bus, seen = EventBus(), []
    bus.on("x", lambda v: seen.append(("a", v)))
    bus.on("x", lambda v: seen.append(("b", v)))
    bus.emit("x", 1)
    assert seen == [("a", 1), ("b", 1)]


def test_handler_removing_itself_skips_nobody():
    bus, seen = EventBus(), []

    def first():
        seen.append("first")
        bus.off("x", first)

    bus.on("x", first)
    bus.on("x", lambda: seen.append("second"))
    bus.emit("x")
    bus.emit("x")
    assert seen == ["first", "second", "second"]


def test_removed_before_its_turn_is_not_called():
    bus, seen = EventBus(), []

    def second():
        seen.append("second")

    bus.on("x", lambda: bus.off("x", second))
    bus.on("x", second)
    bus.on("x", lambda: seen.append("third"))
    bus.emit("x")
    assert seen == ["third"]


def test_added_during_emit_waits_for_next_emit():
    bus, seen = EventBus(), []

    def late():
        seen.append("late")

    def adder():
        seen.append("adder")
        bus.on("x", late)
        bus.off("x", adder)

    bus.on("x", adder)
    bus.emit("x")
    assert seen == ["adder"]
    bus.emit("x")
    assert seen == ["adder", "late"]


def test_once():
    bus, seen = EventBus(), []
    bus.once("x", seen.append)
    bus.emit("x", 1)
    bus.emit("x", 2)
    assert seen == [1]


def test_once_that_emits_again():
    bus, seen = EventBus(), []

    def handler():
        seen.append("called")
        if len(seen) < 5:
            bus.emit("x")

    bus.once("x", handler)
    bus.emit("x")
    assert seen == ["called"]


def test_once_skips_nobody_and_keeps_order():
    bus, seen = EventBus(), []
    bus.on("x", lambda: seen.append("a"))
    bus.once("x", lambda: seen.append("b"))
    bus.on("x", lambda: seen.append("c"))
    bus.emit("x")
    bus.emit("x")
    assert seen == ["a", "b", "c", "a", "c"]


def test_once_removed_early():
    bus, seen = EventBus(), []
    bus.once("x", seen.append)
    bus.off("x", seen.append)
    bus.emit("x", 1)
    assert seen == []


def test_off_unknown():
    bus = EventBus()
    bus.off("nothing", print)
    bus.on("x", print)
    bus.off("x", len)
