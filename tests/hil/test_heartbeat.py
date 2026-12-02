import statistics


def test_heartbeat_present(node):
    assert node.heartbeat() is not None, "no heartbeat on the bus"


def test_period_by_node_clock(node):
    node.flush()
    a, b = node.heartbeat(), node.heartbeat()
    assert a and b
    assert 400 <= b["uptime_ms"] - a["uptime_ms"] <= 600


def test_counter_increments(node):
    a, b = node.heartbeat(), node.heartbeat()
    assert a and b
    assert (b["counter"] - a["counter"]) & 0xFFFF == 1


def test_state_error_active(node):
    hb = node.heartbeat()
    assert hb is not None
    assert hb["can_state"] == 0


def test_arrival_jitter(node, record_property):
    node.flush()
    times = []
    for _ in range(21):
        msg = node.heartbeat_msg()
        assert msg is not None
        times.append(msg.timestamp)
    deltas = [(b - a) * 1000 for a, b in zip(times, times[1:])]
    record_property("period_mean_ms", f"{statistics.mean(deltas):.1f}")
    record_property("period_min_ms", f"{min(deltas):.1f}")
    record_property("period_max_ms", f"{max(deltas):.1f}")
    record_property("period_stdev_ms", f"{statistics.stdev(deltas):.2f}")
    assert all(450 <= d <= 550 for d in deltas)
