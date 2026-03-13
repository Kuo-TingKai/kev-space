#!/usr/bin/env python3
"""
SITL bridge: optional physics (e.g. simple 6-DOF style) and telemetry
injection to QEMU avionics. Run after 'make qemu'.
Sends simulated accel/voltage to firmware via protocol (e.g. 0x7E + payload).
This stub connects and sends periodic telemetry; extend with RocketPy if needed.
"""
import socket
import struct
import time

UART_HOST = "127.0.0.1"
UART_PORT = 5555
DT = 0.01  # 100 Hz


def simple_physics(t: float) -> tuple[float, float]:
    """Returns (accel_z, voltage). Simulate boost then coast."""
    if t < 3.0:
        accel = 9.81 * 2.0  # ~2G boost
    else:
        accel = -9.81 * 0.5  # coast
    voltage = 12.6 - t * 0.02
    if voltage < 10.0:
        voltage = 10.0
    return accel, voltage


def run_bridge():
    print("Bridge: connecting to QEMU UART...")
    s = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
    s.settimeout(2.0)
    try:
        s.connect((UART_HOST, UART_PORT))
    except OSError as e:
        print(f"Error: {e}. Start QEMU first: make qemu")
        return
    print("Bridge: connected. Sending simulated physics (10s).")
    t0 = time.monotonic()
    while (time.monotonic() - t0) < 10.0:
        t = time.monotonic() - t0
        accel, volt = simple_physics(t)
        # If firmware accepted sensor input over UART, we would send here.
        # Current firmware uses internal g_accel_z; this bridge is for
        # future extension (e.g. lock-step sync with physics).
        time.sleep(DT)
    s.close()
    print("Bridge: done.")


if __name__ == "__main__":
    run_bridge()
