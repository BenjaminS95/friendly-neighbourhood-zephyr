#!/usr/bin/env bash
# Attach GDB to the J-Link GDB server, point it at the RTT control block, reset and run.
set -euo pipefail
WS=${ZEPHYR_WS:-$HOME/zephyrproject}
BUILD_DIR=${BUILD_DIR:-$WS/build}
SDK=${ZEPHYR_SDK_INSTALL_DIR:-$HOME/zephyr-sdk-0.16.8}
ELF="$BUILD_DIR/zephyr/zephyr.elf"
[ -f "$ELF" ] || { echo "No ELF at $ELF"; exit 1; }
ADDR=$("$SDK/arm-zephyr-eabi/bin/arm-zephyr-eabi-nm" "$ELF" | awk '$3=="_SEGGER_RTT"{print "0x"$1}')
[ -n "$ADDR" ] || { echo "_SEGGER_RTT not found; is RTT enabled?"; exit 1; }
echo "RTT control block at $ADDR"
exec "$SDK/arm-zephyr-eabi/bin/arm-zephyr-eabi-gdb" "$ELF" \
  -ex "target remote localhost:2331" \
  -ex "monitor exec SetRTTAddr $ADDR" \
  -ex "monitor reset" \
  -ex "monitor go"
