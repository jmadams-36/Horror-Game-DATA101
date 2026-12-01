from facility.events import ChunkChanged, DoorToggled, EventBus


def test_bus_delivers_only_to_subscribers_of_the_type_in_order():
    bus = EventBus()
    seen = []
    bus.subscribe(DoorToggled, lambda e: seen.append(("a", e)))
    bus.subscribe(DoorToggled, lambda e: seen.append(("b", e)))
    bus.subscribe(ChunkChanged, lambda e: seen.append(("c", e)))
    ev = DoorToggled(entity=3, target=1)
    bus.publish(ev)
    assert seen == [("a", ev), ("b", ev)]


def test_publishing_with_no_subscribers_is_harmless():
    EventBus().publish(ChunkChanged(0, 0))
