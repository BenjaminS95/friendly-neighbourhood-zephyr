"""Shared fixtures for the canhub tests. Message layouts come from docs/canhub.dbc."""
import os
import time
from pathlib import Path

import can
import cantools
import pytest

ROOT = Path(__file__).resolve().parent.parent
DBC_PATH = ROOT / "docs" / "canhub.dbc"
PROTOCOL_H = ROOT / "firmware" / "include" / "protocol.h"
KCONFIG = ROOT / "firmware" / "Kconfig"
CHANNEL = os.environ.get("CAN_CHANNEL", "can0")


def pytest_collection_modifyitems(items):
    """Everything under tests/hil/ gets the 'hil' marker automatically."""
    here = Path(__file__).parent
    for item in items:
        rel = Path(str(item.fspath)).relative_to(here)
        if rel.parts and rel.parts[0] == "hil":
            item.add_marker(pytest.mark.hil)


class Node:
    """Talks to the canhub firmware over a python-can bus, encoding and decoding via the DBC."""

    def __init__(self, bus, db):
        self.bus = bus
        self.hb = db.get_message_by_name("Heartbeat")
        self.cmd = db.get_message_by_name("Command")
        self.ack = db.get_message_by_name("CommandAck")

    def flush(self):
        while self.bus.recv(timeout=0) is not None:
            pass

    def wait_for(self, frame_id, timeout=2.0):
        end = time.monotonic() + timeout
        while True:
            remaining = end - time.monotonic()
            if remaining <= 0:
                return None
            msg = self.bus.recv(timeout=remaining)
            if msg is None:
                return None
            if (msg.arbitration_id == frame_id and not msg.is_extended_id
                    and not msg.is_error_frame):
                return msg

    def heartbeat_msg(self, timeout=2.0):
        return self.wait_for(self.hb.frame_id, timeout)

    def heartbeat(self, timeout=2.0):
        msg = self.heartbeat_msg(timeout)
        return None if msg is None else self.hb.decode(bytes(msg.data), decode_choices=False)

    def wait_heartbeat(self, predicate, timeout=3.0):
        """First heartbeat for which predicate(decoded) is true, or None."""
        end = time.monotonic() + timeout
        while True:
            remaining = end - time.monotonic()
            if remaining <= 0:
                return None
            hb = self.heartbeat(timeout=remaining)
            if hb is None:
                return None
            if predicate(hb):
                return hb

    def send(self, frame_id, data, extended=False):
        self.bus.send(can.Message(arbitration_id=frame_id, data=data, is_extended_id=extended))

    def command(self, op, arg=0, timeout=1.0):
        """Send a command and return the decoded ACK dict, or None if no ACK arrived."""
        self.flush()
        self.send(self.cmd.frame_id, self.cmd.encode({"op": op, "arg0": arg}))
        msg = self.wait_for(self.ack.frame_id, timeout)
        return None if msg is None else self.ack.decode(bytes(msg.data), decode_choices=False)


@pytest.fixture(scope="session")
def db():
    return cantools.database.load_file(str(DBC_PATH))


@pytest.fixture(scope="session")
def protocol_h_text():
    return PROTOCOL_H.read_text()


@pytest.fixture(scope="session")
def kconfig_text():
    return KCONFIG.read_text()


@pytest.fixture(scope="session")
def bus():
    b = can.Bus(channel=CHANNEL, interface="socketcan")
    yield b
    b.shutdown()


@pytest.fixture(scope="session")
def node(bus, db):
    return Node(bus, db)

    
@pytest.fixture
def filtered_node(db):
    """Node on its own socket that only receives heartbeats and ACKs.

    Keeps a flood of unrelated traffic out of the Python process.
    """
    ids = [db.get_message_by_name(n).frame_id for n in ("Heartbeat", "CommandAck")]
    filters = [{"can_id": i, "can_mask": 0x7FF, "extended": False} for i in ids]
    b = can.Bus(channel=CHANNEL, interface="socketcan", can_filters=filters)
    yield Node(b, db)
    b.shutdown()


@pytest.fixture
def node_factory(db):
    return lambda bus: Node(bus, db)
