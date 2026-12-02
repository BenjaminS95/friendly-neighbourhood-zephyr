import statistics
import time

import pytest

LED_SET, LED_TOGGLE, PING = 0x01, 0x02, 0x03


@pytest.fixture(autouse=True)
def led_off(node):
    ack = node.command(LED_SET, 0)
    assert ack is not None, "no ACK while resetting the LED"
    assert node.wait_heartbeat(lambda h: h["led_state"] == 0)


@pytest.mark.parametrize("op", [LED_SET, LED_TOGGLE, PING])
def test_known_ops_are_acked(node, op):
    assert node.command(op, 0) == {"ack_op": op, "result": 0}


def test_led_set_reflected_in_heartbeat(node):
    assert node.command(LED_SET, 1) == {"ack_op": LED_SET, "result": 0}
    assert node.wait_heartbeat(lambda h: h["led_state"] == 1), "LED never reported on"
    assert node.command(LED_SET, 0) == {"ack_op": LED_SET, "result": 0}
    assert node.wait_heartbeat(lambda h: h["led_state"] == 0), "LED never reported off"


def test_toggle_reflected_in_heartbeat(node):
    assert node.command(LED_TOGGLE)["result"] == 0
    assert node.wait_heartbeat(lambda h: h["led_state"] == 1)
    assert node.command(LED_TOGGLE)["result"] == 0
    assert node.wait_heartbeat(lambda h: h["led_state"] == 0)


@pytest.mark.parametrize("op", [0x00, 0x04, 0x77, 0xFF])
def test_unknown_op_is_rejected(node, op):
    assert node.command(op) == {"ack_op": op, "result": 0xFF}


@pytest.mark.parametrize("data", [b"", b"\x02"], ids=["dlc0", "dlc1"])
def test_short_frame_is_ignored_and_node_survives(node, data):
    node.flush()
    node.send(node.cmd.frame_id, data)
    assert node.wait_for(node.ack.frame_id, timeout=0.5) is None
    assert node.heartbeat() is not None, "node stopped sending heartbeats"


def test_extended_id_command_is_ignored(node):
    node.flush()
    node.send(node.cmd.frame_id, [LED_TOGGLE, 0], extended=True)
    assert node.wait_for(node.ack.frame_id, timeout=0.5) is None


def test_ack_latency(node, record_property):
    samples = []
    for _ in range(30):
        t0 = time.perf_counter()
        ack = node.command(PING)
        samples.append((time.perf_counter() - t0) * 1000)
        assert ack == {"ack_op": PING, "result": 0}
    samples.sort()
    record_property("ack_latency_median_ms", f"{statistics.median(samples):.2f}")
    record_property("ack_latency_p95_ms", f"{samples[int(len(samples) * 0.95) - 1]:.2f}")
    record_property("ack_latency_max_ms", f"{samples[-1]:.2f}")
    assert samples[-1] < 100
