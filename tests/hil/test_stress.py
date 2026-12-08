"""Load and robustness tests. Measurements are recorded into the JUnit report."""
import contextlib
import os
import shutil
import statistics
import subprocess
import time
from pathlib import Path

import can
import pytest

CHANNEL = os.environ.get("CAN_CHANNEL", "can0")
BITRATE = 500_000
FRAME_BITS = 125   # approx. bits on the wire for a standard 8-byte frame, incl. stuffing and interframe space
FLOOD_ID = "7FF"   # lowest priority; never matches the node's RX filter
PING = 0x03


def tx_packets():
    return int(Path(f"/sys/class/net/{CHANNEL}/statistics/tx_packets").read_text())


@contextlib.contextmanager
def flood(load_pct):
    """Background traffic from cangen at roughly load_pct of the bus capacity."""
    if load_pct == 0:
        yield
        return
    if shutil.which("cangen") is None:
        pytest.skip("cangen (can-utils) not installed")
    fps = load_pct / 100 * BITRATE / FRAME_BITS
    proc = subprocess.Popen(
        ["cangen", CHANNEL, "-g", f"{1000 / fps:.4f}", "-I", FLOOD_ID, "-L", "8", "-D", "r", "-p", "10"],
        stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    try:
        time.sleep(0.5)
        if proc.poll() is not None:
            pytest.fail("cangen exited immediately; check its options with 'cangen -h'")
        yield
    finally:
        proc.terminate()
        proc.wait(timeout=5)


@pytest.mark.stress
@pytest.mark.parametrize("load", [0, 30, 60, 80])
def test_ack_latency_under_load(filtered_node, load, record_property):
    n = filtered_node
    samples, lost = [], 0
    with flood(load):
        tx0, t0 = tx_packets(), time.monotonic()
        for _ in range(200):
            t = time.perf_counter()
            try:
                ack = n.command(PING, timeout=0.5)
            except can.CanError:
                ack = None
            if ack == {"ack_op": PING, "result": 0}:
                samples.append((time.perf_counter() - t) * 1000)
            else:
                lost += 1
        achieved_fps = (tx_packets() - tx0) / (time.monotonic() - t0)

        n.flush()
        stamps = []
        for _ in range(11):
            msg = n.heartbeat_msg(timeout=2.0)
            assert msg is not None, "heartbeat lost under load"
            stamps.append(msg.timestamp)

    deltas = [(b - a) * 1000 for a, b in zip(stamps, stamps[1:])]
    assert samples, "no ACK received at all"
    samples.sort()
    p95 = samples[max(0, int(len(samples) * 0.95) - 1)]

    record_property("target_load_pct", str(load))
    record_property("achieved_load_pct", f"{achieved_fps * FRAME_BITS / BITRATE * 100:.0f}")
    record_property("ack_latency_median_ms", f"{statistics.median(samples):.2f}")
    record_property("ack_latency_p95_ms", f"{p95:.2f}")
    record_property("ack_latency_max_ms", f"{samples[-1]:.2f}")
    record_property("acks_lost", str(lost))
    record_property("heartbeat_period_min_ms", f"{min(deltas):.1f}")
    record_property("heartbeat_period_max_ms", f"{max(deltas):.1f}")

    if load <= 80:                       # was: <= 60
        assert lost == 0, f"{lost} of 200 commands got no ACK"
    assert p95 < 10, f"p95 {p95:.1f} ms"
    assert samples[-1] < 20
    assert all(480 <= d <= 520 for d in deltas), "heartbeat period drifted under load"


@pytest.mark.stress
@pytest.mark.parametrize("rate", [100, 250, 500, 1000, 2000, 3000, 3400])
def test_command_storm(filtered_node, rate, record_property):
    n = filtered_node
    ack_id = n.ack.frame_id
    frame = n.cmd.encode({"op": PING, "arg0": 0})
    target = int(rate * 3.0)
    sent = acked = send_errors = 0

    n.flush()
    start = next_t = time.perf_counter()
    while sent + send_errors < target:
        if time.perf_counter() >= next_t:
            try:
                n.send(n.cmd.frame_id, frame)
                sent += 1
            except can.CanError:
                send_errors += 1
            next_t += 1.0 / rate
        msg = n.bus.recv(timeout=0)
        while msg is not None:
            acked += msg.arbitration_id == ack_id
            msg = n.bus.recv(timeout=0)
    elapsed = time.perf_counter() - start

    end = time.monotonic() + 1.0          # let the last ACKs arrive
    while time.monotonic() < end:
        msg = n.bus.recv(timeout=0.1)
        if msg is not None and msg.arbitration_id == ack_id:
            acked += 1

    loss_pct = 100 * (1 - acked / sent) if sent else 100.0
    record_property("rate_target_per_s", str(rate))
    record_property("rate_achieved_per_s", f"{sent / elapsed:.0f}")
    record_property("commands_sent", str(sent))
    record_property("acks_received", str(acked))
    record_property("send_errors", str(send_errors))
    record_property("loss_pct", f"{loss_pct:.2f}")

    assert n.heartbeat(timeout=3.0) is not None, "node stopped sending heartbeats after the storm"
    if rate <= 2000:
        assert acked == sent, f"{sent - acked} commands unanswered at {rate}/s"
