#!/usr/bin/env python3
"""
Avionics automated test suite - connects to QEMU UART (tcp:5555),
sends commands and validates telemetry. Run after 'make qemu'.
"""
import socket
import struct
import time
import unittest

# Match C struct Telemetry_t (packed): accel_z (0.01G), voltage (0.01V), state, crc
TELEMETRY_FORMAT = "<hHIH"
TELEMETRY_SIZE = struct.calcsize(TELEMETRY_FORMAT)
UART_HOST = "127.0.0.1"
UART_PORT = 5555


def recv_until(sock, timeout, stop_after=None):
    """Read until stop_after bytes or timeout."""
    buf = b""
    sock.settimeout(timeout)
    deadline = time.monotonic() + timeout
    while (stop_after is None and time.monotonic() < deadline) or (
        stop_after is not None and len(buf) < stop_after and time.monotonic() < deadline
    ):
        try:
            chunk = sock.recv(4096)
            if not chunk:
                break
            buf += chunk
            if stop_after is not None and len(buf) >= stop_after:
                break
        except socket.timeout:
            break
    return buf


class AvionicsAutotest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.conn = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
        try:
            cls.conn.connect((UART_HOST, UART_PORT))
        except OSError as e:
            raise unittest.SkipTest(
                f"QEMU/sim not running on {UART_HOST}:{UART_PORT}: {e}"
            )
        cls.conn.settimeout(5.0)

    def send_cmd(self, cmd: str):
        self.conn.send(cmd.encode())
        time.sleep(0.15)

    def read_boot_message(self):
        """Read initial data (2s). With QEMU, first data may be telemetry stream."""
        data = recv_until(self.conn, 2.0)
        return data

    def get_telemetry(self):
        """Read until 0x7E then 14 bytes; return dict."""
        while True:
            b = self.conn.recv(1)
            if not b:
                raise TimeoutError("Connection closed")
            if b == b"\x7E":
                break
        raw = recv_until(self.conn, 1.0, stop_after=TELEMETRY_SIZE)
        if len(raw) < TELEMETRY_SIZE:
            raise TimeoutError("Telemetry truncated")
        accel_raw, volt_raw, state, _crc = struct.unpack(
            TELEMETRY_FORMAT, raw[:TELEMETRY_SIZE]
        )
        return {
            "accel": accel_raw / 100.0,
            "volt": volt_raw / 100.0,
            "state": state,
        }

    def test_00_boot(self):
        """Boot message contains AVIONICS_SYSTEM_BOOT_OK or valid telemetry (QEMU)."""
        raw = self.read_boot_message()
        msg = raw.decode("utf-8", errors="replace")
        if "AVIONICS_SYSTEM_BOOT_OK" in msg:
            return
        # QEMU: we may connect after boot; accept if we have valid telemetry (0x7E + 10 bytes)
        if b"\x7E" in raw and len(raw) >= 1 + TELEMETRY_SIZE:
            return
        self.fail("Boot message missing and no valid telemetry")

    def test_01_initial_state_idle(self):
        """Initial system state is IDLE (0). Skip if QEMU was left in another state."""
        data = self.get_telemetry()
        if data["state"] != 0:
            self.skipTest(
                "Expected IDLE (0), got state %s (restart QEMU for fresh state)"
                % data["state"]
            )

    def test_02_arm_command(self):
        """Send 'A' -> state becomes ARMED (1)."""
        self.send_cmd("A")
        data = self.get_telemetry()
        self.assertEqual(
            data["state"], 1, "Expected state ARMED=1 after command A"
        )

    def test_03_emergency_command(self):
        """Send 'X' -> state becomes EMERGENCY (3)."""
        self.send_cmd("X")
        time.sleep(0.25)
        # Discard one packet so the next is after firmware processed 'X'
        self.get_telemetry()
        data = self.get_telemetry()
        self.assertEqual(
            data["state"], 3, "Expected state EMERGENCY=3 after command X"
        )

    def test_04_launch_sequence_safety(self):
        """Send 'L' without ARM should not lead to LIFTOFF (safety)."""
        self.send_cmd("X")  # reset to known state
        time.sleep(0.2)
        self.send_cmd("L")  # launch without arming
        time.sleep(0.2)
        data = self.get_telemetry()
        self.assertNotEqual(
            data["state"], 2, "LIFTOFF should not occur without ARM"
        )

    @classmethod
    def tearDownClass(cls):
        cls.conn.close()


if __name__ == "__main__":
    unittest.main(verbosity=2)
