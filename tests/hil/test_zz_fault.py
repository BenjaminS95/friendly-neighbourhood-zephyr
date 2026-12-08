"""Fault injection: bitrate mismatch, then recovery.

Opt-in: CANHUB_FAULT_TESTS=1 and passwordless sudo for 'ip link set can0 ...'.
Runs last because it takes the interface down.
"""
import os
import subprocess
import time

import can
import pytest

CHANNEL = os.environ.get("CAN_CHANNEL", "can0")
GOOD_BITRATE, BAD_BITRATE = 500_000, 250_000

pytestmark = [
    pytest.mark.fault,
    pytest.mark.skipif(os.environ.get("CANHUB_FAULT_TESTS") != "1",
                       reason="opt-in: set CANHUB_FAULT_TESTS=1"),
]


def set_link(bitrate):
    def ip(*args):
        subprocess.run(["sudo", "-n", "ip", "link", "set", CHANNEL, *args], check=True, timeout=10)
    ip("down")
    ip("type", "can", "bitrate", str(bitrate))
    ip("up")

def test_bitrate_mismatch_recovery(node_factory, record_property):
    try:
        print("\nswitching can0 to the wrong bitrate for 10 s", flush=True)
        set_link(BAD_BITRATE)
        time.sleep(10)
    finally:
        set_link(GOOD_BITRATE)
        print("bitrate restored, observing", flush=True)
    t_restored = time.monotonic()

    def observe(n, limit_s, t_ref):
        """Print state changes; return seconds since t_ref when error-active, else None."""
        last = None
        while time.monotonic() - t_ref < limit_s:
            hb = n.heartbeat(timeout=2)
            if hb is None:
                continue
            if hb["can_state"] != last:
                print(f"t={time.monotonic() - t_ref:5.1f}s can_state={hb['can_state']}", flush=True)
                last = hb["can_state"]
            if hb["can_state"] == 0:
                return time.monotonic() - t_ref
        return None

    with can.Bus(channel=CHANNEL, interface="socketcan") as bus:
        n = node_factory(bus)
        passive_s = observe(n, 30, t_restored)            # phase 1: listen only
        frames = elapsed = None
        if passive_s is None:                             # phase 2: feed it valid frames
            print("not error-active yet; sending PINGs in bursts of 10, watching can_state", flush=True)
            sent, t0, last = 0, time.monotonic(), None
            while time.monotonic() - t0 < 30:
                for _ in range(10):
                    assert n.command(0x03) == {"ack_op": 0x03, "result": 0}
                    sent += 1
                hb = n.heartbeat(timeout=1.0)
                if hb is None:
                    continue
                if hb["can_state"] != last:
                    print(f"after {sent} PINGs ({time.monotonic() - t0:4.1f}s): can_state={hb['can_state']}",
                          flush=True)
                    last = hb["can_state"]
                if hb["can_state"] == 0:
                    frames, elapsed = sent, time.monotonic() - t0
                    break

    record_property("recovered_listen_only_s", "none" if passive_s is None else f"{passive_s:.1f}")
    record_property("pings_to_error_active", "none" if frames is None else str(frames))
    record_property("seconds_to_error_active", "none" if elapsed is None else f"{elapsed:.1f}")
    assert passive_s is not None or frames is not None, "node never returned to error-active, even with traffic"
    assert frames is None or frames <= 100, f"recovery needed {frames} frames"
