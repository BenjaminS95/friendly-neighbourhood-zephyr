# CANHUB Telemetry: Zephyr CAN node with a remote hardware-in-the-loop lab

[![HIL](https://github.com/BenjaminS95/friendly-neighbourhood-zephyr/actions/workflows/hil.yaml/badge.svg)](https://github.com/BenjaminS95/friendly-neighbourhood-zephyr/actions/workflows/hil.yaml)

A Zephyr RTOS application for the NXP MR-CANHUBK3 (S32K344) that acts as a CAN node: periodic
heartbeat, command/ACK handling, bus-state monitoring, and RTT logging. It is built, flashed and
tested on real hardware through a Raspberry Pi bench reachable over a VPN.

![Bench](boardSetup1.jpg)

## Hardware Architecture

```mermaid
flowchart LR
  PC["Dev PC<br/>Windows + WSL2"] -- "NetBird VPN" --> Pi["Raspberry Pi<br/>build / flash / test"]
  Pi -- "USB" --> JL["SEGGER J-Link"]
  JL -- "SWD + RTT" --> Board["MR-CANHUBK3<br/>S32K344, Zephyr 3.7"]
  Pi -- "USB" --> PCAN["PEAK PCAN-USB"]
  PCAN -- "CAN 500 kbit/s" --> Board
```

This project uses four main hardware components to develop, program, debug, and test CAN communication on the NXP MR-CANHUBK3 evaluation board.

### 1. Raspberry Pi – Remote Gateway and Debug Host

The Raspberry Pi acts as the remote hardware gateway between the development environment and the embedded target.
It provides a Linux-based environment for running SEGGER J-Link debugging services and exposing the target's debugging interface over the network.

**Main responsibilities:**
- Builds and flashes the firmware (Zephyr and the J-Link tools are installed on the Pi).
- Hosts the GitHub Actions self-hosted runner that runs the hardware-in-the-loop tests on every push.
- Hosts the PEAK PCAN-USB adapter, exposed as the SocketCAN interface can0.
- Hosts the SEGGER J-Link GDB Server.
- Provides remote access to the target through the J-Link debugger.
- Handles SWD debugging and firmware programming requests from the development host.
- Provides access to the target's SEGGER RTT output over the network.
- Uses NetBird VPN to establish secure connectivity with the Windows/WSL2 development environment.

**Role in the project:**
The Raspberry Pi allows firmware development, flashing, and debugging without requiring the developer's computer to be physically connected to the target board.

### 2. NXP MR-CANHUBK3 – Embedded Target Board
The NXP MR-CANHUBK3 is the main embedded hardware platform used for developing and testing CAN communication and telemetry applications.
It is based on the NXP S32K344 automotive microcontroller, featuring an Arm Cortex-M7 processor with lockstep architecture.
The board is designed for mobile robotics and automotive applications, providing multiple CAN FD interfaces and automotive Ethernet connectivity.

**Main hardware features:**
- NXP S32K344 automotive microcontroller.
- Six CAN FD interfaces (CAN0–CAN5).
- Multiple CAN transceiver technologies, including standard CAN FD, CAN FD with Signal Improvement Capability (SIC), and Secure CAN.
- 100BASE-T1 automotive Ethernet interface.
- UART, SPI, I2C, GPIO, and PWM interfaces.
- Onboard RGB LED and other development peripherals.
- External SWD/JTAG debugging connectors.

**Main responsibilities:**
- Runs the embedded application developed using Zephyr RTOS.
- Implements CAN frame transmission and reception.
- Processes and interprets incoming CAN messages.
- Generates telemetry and diagnostic information.
- Provides application-level status through SEGGER RTT.
- Supports testing of multiple CAN communication interfaces.

**Role in the project:**
The MR-CANHUBK3 is the central embedded target. All CAN communication logic, firmware functionality, and application-level processing are executed on this board.

### 3. SEGGER J-Link – Hardware Debugger and Programmer
SEGGER J-Link is the hardware debugging and programming interface used to communicate with the S32K344 microcontroller.
It provides access to the target through the Serial Wire Debug (SWD) interface and is connected to the Raspberry Pi, which hosts the J-Link GDB Server.

**Main responsibilities:**
- Programs firmware into the target microcontroller's flash memory.
- Provides hardware debugging through SWD.
- Supports breakpoints, stepping, register inspection, and memory inspection.
- Enables remote debugging through the J-Link GDB Server.
- Provides SEGGER Real-Time Transfer (RTT) for application diagnostics and telemetry.

**Role in the project:**
J-Link provides the low-level hardware interface required to program and debug the MR-CANHUBK3. By hosting the J-Link GDB Server on the Raspberry Pi, the debugger can be accessed remotely from the development environment.
RTT also provides a communication channel for application logs and diagnostic messages without requiring a dedicated UART console connection.

### 4. PEAK-System PCAN – CAN Bus Interface and Analyzer
The PEAK-System PCAN interface provides the connection between the development computer and the Raspberry Pi.
It allows the developer to monitor, transmit, and analyze CAN messages exchanged between the MR-CANHUBK3 and other CAN nodes.
The PCAN hardware connects to the Raspberry Pi through USB and appears as the SocketCAN interface can0 and interfaces with the physical CAN network through its CAN connector.

**Main responsibilities:**
- Monitors CAN bus traffic in real time.
- Transmits CAN frames to the MR-CANHUBK3.
- Receives and displays CAN frames transmitted by the target.
- Supports testing of standard CAN and, depending on the PCAN model, CAN FD communication.
- Enables CAN protocol validation and troubleshooting.
- Uses Python (python-can) and can-utils for automated tests.

**Role in the project:**
PCAN acts as the external CAN communication and testing interface. It allows the developer to interact with the physical CAN network independently of the J-Link debugging connection.
It is particularly useful for validating CAN identifiers, payloads, transmission timing, reception filters, and communication reliability.


## CAN protocol

The authoritative definition is [`docs/canhub.dbc`](docs/canhub.dbc), which works with standard tools
(SavvyCAN, Vector CANdb++, `cantools`). Live decoding on the bench Pi (needs `pip install cantools`):
```bash
candump can0 | cantools decode docs/canhub.dbc
```

| ID | Dir | Payload |
|----|-----|---------|
| 0x100 | node → bus, every 500 ms | `uptime_ms` u32, `counter` u16, `can_state` u8, `led_state` u8 (little endian) |
| 0x200 | bus → node | `op` u8 (1 set LED, 2 toggle, 3 ping), `arg0` u8 |
| 0x201 | node → bus | `op` u8, `result` u8 (0 = OK, 0xFF = unknown op) |

## Quick start

### Prerequisites
- Zephyr v3.7.0 workspace in `~/zephyrproject` with its Python venv (`~/zephyrproject/.venv`)
  and Zephyr SDK 0.16.8 (`arm-zephyr-eabi` toolchain)
- SEGGER J-Link software (tested with V9.96), probe connected to the board's SWD header
- PEAK PCAN-USB connected to the board's CAN connector (SocketCAN interface `can0`)
- Board powered separately

### Clone
```bash
git clone git@github.com:BenjaminS95/friendly-neighbourhood-zephyr.git
cd friendly-neighbourhood-zephyr
```

### Build and flash
```bash
tools/zflash.sh firmware
```
This stops any running J-Link GDB server, builds `firmware/` for `mr_canhubk3`, flashes it
through the J-Link, and restarts the GDB server (RTT on port 19021).

Build only, without flashing:
```bash
APP="$PWD/firmware"          # run from the repo root
source ~/zephyrproject/.venv/bin/activate
source ~/zephyrproject/zephyr/zephyr-env.sh
cd ~/zephyrproject
west build -p always -b mr_canhubk3 "$APP"
```

### Log output (RTT)
```bash
tools/attach.sh             # attach GDB, set the RTT address, reset and run (keep this terminal open)
nc <pi-address> 19021       # in another terminal, or from another machine over the VPN
```
The RTT server accepts one client at a time.

### CAN interface
On the bench Pi, `can0` is configured automatically at 500 kbit/s by systemd-networkd
(`docs/pi-setup/80-can0.network`). To bring it up manually:
```bash
sudo ip link set can0 up type can bitrate 500000
```

### Run the tests
```bash
pip install -r tools/requirements.txt
python3 -m pytest -m "not hil" -v     # host tests: DBC vs firmware sources, no hardware needed
python3 -m pytest -m hil -v           # on the bench Pi, board running and can0 up
```
The HIL tests check the heartbeat (presence, period, counter, state, arrival jitter) and the
command path (ACKs, LED state in the heartbeat, unknown ops, short frames, extended IDs, ACK
latency). `CAN_CHANNEL` selects another SocketCAN interface.

### Manual checks
```bash
candump -tA can0            # heartbeat every 500 ms
cansend can0 200#0200       # toggle the LED, expect ACK 201#0200
```

## Tests
```bash
python3 -m pytest -m "not hil" -v
================================================= test session starts ==================================================
cachedir: .pytest_cache
configfile: pytest.ini
testpaths: tests
plugins: platformdirs-4.14.7
collected 23 items / 18 deselected / 5 selected

tests/test_protocol.py::test_dbc_has_expected_messages PASSED                                                    [ 20%]
tests/test_protocol.py::test_ids_match_header PASSED                                                             [ 40%]
tests/test_protocol.py::test_heartbeat_layout_matches_c_struct PASSED                                            [ 60%]
tests/test_protocol.py::test_command_ops_match_header PASSED                                                     [ 80%]
tests/test_protocol.py::test_heartbeat_cycle_time_matches_kconfig PASSED                                         [100%]

=========================================== 5 passed, 18 deselected in 0.19s ===========================================
python3 -m pytest -m hil -v
================================================= test session starts ==================================================
cachedir: .pytest_cache
configfile: pytest.ini
testpaths: tests
plugins: platformdirs-4.14.7
collected 23 items / 5 deselected / 18 selected

tests/hil/test_commands.py::test_known_ops_are_acked[1] PASSED                                                   [  5%]
tests/hil/test_commands.py::test_known_ops_are_acked[2] PASSED                                                   [ 11%]
tests/hil/test_commands.py::test_known_ops_are_acked[3] PASSED                                                   [ 16%]
tests/hil/test_commands.py::test_led_set_reflected_in_heartbeat PASSED                                           [ 22%]
tests/hil/test_commands.py::test_toggle_reflected_in_heartbeat PASSED                                            [ 27%]
tests/hil/test_commands.py::test_unknown_op_is_rejected[0] PASSED                                                [ 33%]
tests/hil/test_commands.py::test_unknown_op_is_rejected[4] PASSED                                                [ 38%]
tests/hil/test_commands.py::test_unknown_op_is_rejected[119] PASSED                                              [ 44%]
tests/hil/test_commands.py::test_unknown_op_is_rejected[255] PASSED                                              [ 50%]
tests/hil/test_commands.py::test_short_frame_is_ignored_and_node_survives[dlc0] PASSED                           [ 55%]
tests/hil/test_commands.py::test_short_frame_is_ignored_and_node_survives[dlc1] PASSED                           [ 61%]
tests/hil/test_commands.py::test_extended_id_command_is_ignored PASSED                                           [ 66%]
tests/hil/test_commands.py::test_ack_latency PASSED                                                              [ 72%]
tests/hil/test_heartbeat.py::test_heartbeat_present PASSED                                                       [ 77%]
tests/hil/test_heartbeat.py::test_period_by_node_clock PASSED                                                    [ 83%]
tests/hil/test_heartbeat.py::test_counter_increments PASSED                                                      [ 88%]
tests/hil/test_heartbeat.py::test_state_error_active PASSED                                                      [ 94%]
tests/hil/test_heartbeat.py::test_arrival_jitter PASSED                                                          [100%]

========================================== 18 passed, 5 deselected in 24.16s ===========================================
```

## Lessons learned
- S32K344 has no `HAS_SEGGER_RTT` in Zephyr 3.7, so RTT needs it declared in the app Kconfig.
- The J-Link RTT server accepts one client at a time.
- A self-hosted runner only picks up jobs whose labels all match, so the custom hil label has to be registered.
- A runner service doesn't read your shell profile; its PATH is saved when it's configured.
- A VPN tunnel with a low MTU can hang SSH during key exchange while small pings still work.

### RX overflow found and fixed

The command storm initially showed lost commands above 2000 commands/s: at 3000/s only 5704 of
9000 commands were acknowledged (36.6% loss), and at 3400/s 5127 of 10200 (49.7% loss). The RTT log
showed Zephyr's `Msgq overflowed` error for frame 0x200. The RX queue was only 16 deep and the RX
thread logged every frame over RTT. Deepening the queue to 64 entries and moving the per-frame
log line to debug level removed the loss: 0 lost commands at 3000/s and 3400/s (the bus is close to
saturated at that rate), verified on the bench. The storm test now fails if any command is lost
up to 3400/s.

## Continuous integration
Every push to `main` runs two jobs. `host-tests` (GitHub-hosted) checks that the DBC, `protocol.h`
and `Kconfig` agree. `hil` (self-hosted runner on the bench Pi) builds the firmware, flashes the
board, runs the pytest HIL suite against the real CAN bus, and publishes a results and
measurements table on the run's summary page, with the `candump` trace and JUnit report as
artifacts. Documentation-only changes skip the run.

Runner prerequisites: Zephyr 3.7.0 workspace in `~/zephyrproject`, SDK 0.16.8, SEGGER J-Link
software, `can-utils`, and the runner registered with the label `hil`.

## Roadmap

### Done
- [x] Zephyr CAN node on MR-CANHUBK3 (S32K344): periodic heartbeat, command/ACK handling, bus-state reporting
- [x] RTT logging over a remote J-Link (Raspberry Pi gateway reachable over a VPN)
- [x] pytest suite: 5 host tests and 18 hardware-in-the-loop tests (heartbeat, commands, robustness, latency, jitter)
- [x] Hardware-in-the-loop CI on a self-hosted runner
- [x] DBC database (`docs/canhub.dbc`)

### Planned

**1. Bus statistics**
Report TX/RX frame counts, error counters, bus-off recoveries and bus load in a new periodic message,
for example on ID `0x110` (proposed). The tests checks that the counters behave sensibly.

**2. Stress and fault tests**
Flood the bus from the Pi and verify that no commands are lost and ACK latency stays bounded.
Force a bus-off condition (for example by disconnecting the transceiver or injecting errors)
and measure how long recovery takes. Results (frame loss, latency, recovery time) will be recorded here.

**3. Diagnostics: UDS over ISO-TP**
Add an ISO-TP transport (ISO 15765-2, using Zephyr's ISO-TP library) and a small UDS server
supporting the following services:

| Service | SID |
|---|---|
| DiagnosticSessionControl | 0x10 |
| ECUReset | 0x11 |
| ReadDataByIdentifier | 0x22 |
| TesterPresent | 0x3E |

Tested from the Pi with `udsoncan` or the `can-utils` ISO-TP tools.

### Ideas (not committed)
- Telemetry dashboard on the Pi, reachable over the VPN
- CAN FD, which needs hardware beyond the classic PCAN-USB (for example two board channels wired together)
- CAN bootloader / firmware update


## License
MIT
