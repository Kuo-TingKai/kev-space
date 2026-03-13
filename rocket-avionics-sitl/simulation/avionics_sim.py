#!/usr/bin/env python3
"""
Standalone avionics logic simulator - same state machine, power, telemetry
as firmware. Allows running tests without ARM toolchain or QEMU.
Listen on 127.0.0.1:5555; accepts 'A','X','S' and sends telemetry with 0x7E header.
"""
import socket
import struct
import time
import threading

PKT_HEADER = 0x7E
BATT_CRITICAL = 10.5
ACCEL_LIFTOFF = 2.0
ACCEL_FAULT_MAX = 20.0
# Fixed-point: accel 0.01G, voltage 0.01V (match firmware)
TELEMETRY_FORMAT = "<hHIH"
TELEMETRY_SIZE = struct.calcsize(TELEMETRY_FORMAT)

SYS_IDLE, SYS_ARMED, SYS_LIFTOFF, SYS_EMERGENCY = 0, 1, 2, 3


def crc16_ccitt(data: bytes) -> int:
    crc = 0xFFFF
    for b in data:
        crc ^= (b << 8)
        for _ in range(8):
            if crc & 0x8000:
                crc = ((crc << 1) ^ 0x1021) & 0xFFFF
            else:
                crc = (crc << 1) & 0xFFFF
    return crc


class AvionicsSim:
    def __init__(self):
        self.state = SYS_IDLE
        self.bus_voltage = 12.0
        self.accel_z = 0.0
        self.rails = [True, True, True]
        self._lock = threading.Lock()

    def set_voltage(self, v: float):
        with self._lock:
            self.bus_voltage = v

    def set_accel(self, a: float):
        with self._lock:
            self.accel_z = a

    def cmd(self, c: str):
        with self._lock:
            if c in ("A", "S"):
                self.state = SYS_ARMED
            elif c == "X":
                self.state = SYS_EMERGENCY

    def step(self):
        """One logic step; returns (telemetry_packet, event_strings)."""
        events = []
        with self._lock:
            if self.bus_voltage < BATT_CRITICAL:
                if self.rails[2]:
                    self.rails[2] = False
                    events.append("EVENT:LOAD_SHED_RAIL2\n")
                self.state = SYS_EMERGENCY
            if self.accel_z > ACCEL_FAULT_MAX or self.accel_z < -ACCEL_FAULT_MAX:
                if self.state == SYS_LIFTOFF:
                    self.state = SYS_EMERGENCY
                    events.append("CRITICAL: SENSOR_FAULT_ABORT_SEQUENCE\n")
            elif self.state == SYS_ARMED and self.accel_z > ACCEL_LIFTOFF:
                self.state = SYS_LIFTOFF
                events.append("EVENT:LIFTOFF_DETECTED\n")
            accel_raw = int(round(self.accel_z * 100.0))
            volt_raw = int(round(self.bus_voltage * 100.0))
            payload = struct.pack(
                "<hHI",
                accel_raw,
                volt_raw,
                self.state,
            )
            crc = crc16_ccitt(payload)
            pkt = bytes([PKT_HEADER]) + payload + struct.pack("<H", crc)
        return pkt, events


def run_server(port: int = 5555):
    sim = AvionicsSim()
    sock = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
    sock.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
    sock.bind(("127.0.0.1", port))
    sock.listen(1)
    print(f"Avionics sim listening on 127.0.0.1:{port}")
    print("Send A=ARM, X=Emergency. Telemetry: 0x7E + <hHIH> + CRC16")

    client, _ = sock.accept()
    client.send(b"AVIONICS_SYSTEM_BOOT_OK\n")
    client.setblocking(False)
    last_telemetry = time.monotonic()
    try:
        while True:
            now = time.monotonic()
            try:
                data = client.recv(128)
                if data:
                    for c in data.decode("utf-8", errors="ignore"):
                        if c in "AXS":
                            sim.cmd(c)
            except BlockingIOError:
                pass
            if now - last_telemetry >= 0.01:
                pkt, events = sim.step()
                for e in events:
                    client.send(e.encode())
                client.send(pkt)
                last_telemetry = now
            time.sleep(0.005)
    except (ConnectionResetError, BrokenPipeError):
        pass
    finally:
        client.close()
    sock.close()


if __name__ == "__main__":
    run_server(5555)
