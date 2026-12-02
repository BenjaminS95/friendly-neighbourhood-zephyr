"""Consistency between the DBC and the firmware sources. Needs no hardware."""
import re
import struct


def test_dbc_has_expected_messages(db):
    names = {m.name for m in db.messages}
    assert {"Heartbeat", "Command", "CommandAck"} <= names


def test_ids_match_header(db, protocol_h_text):
    ids = {n: int(v, 16)
           for n, v in re.findall(r"#define\s+(CAN_ID_\w+)\s+(0x[0-9A-Fa-f]+)", protocol_h_text)}
    assert ids["CAN_ID_HEARTBEAT"] == db.get_message_by_name("Heartbeat").frame_id
    assert ids["CAN_ID_CMD"] == db.get_message_by_name("Command").frame_id
    assert ids["CAN_ID_CMD_ACK"] == db.get_message_by_name("CommandAck").frame_id


def test_heartbeat_layout_matches_c_struct(db):
    hb = db.get_message_by_name("Heartbeat")
    values = {"uptime_ms": 0x01020304, "counter": 0x0506, "can_state": 3, "led_state": 1}
    assert hb.length == 8
    assert hb.encode(values) == struct.pack("<IHBB", 0x01020304, 0x0506, 3, 1)


def test_command_ops_match_header(db, protocol_h_text):
    header_ops = {name: int(val, 16)
                  for name, val in re.findall(r"\bCMD_(\w+)\s*=\s*(0x[0-9A-Fa-f]+)", protocol_h_text)}
    op_signal = db.get_message_by_name("Command").get_signal_by_name("op")
    dbc_ops = {getattr(v, "name", str(v)): k for k, v in op_signal.choices.items()}
    assert dbc_ops == header_ops


def test_heartbeat_cycle_time_matches_kconfig(db, kconfig_text):
    m = re.search(r"config APP_HEARTBEAT_MS\s+int\s+\"[^\"]*\"\s+default\s+(\d+)", kconfig_text)
    assert m, "APP_HEARTBEAT_MS default not found in firmware/Kconfig"
    assert db.get_message_by_name("Heartbeat").cycle_time == int(m.group(1))
