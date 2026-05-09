#!/usr/bin/env python3
"""
Serial-to-WebSocket Bridge — replaces the ESP32 gateway.

Reads CSV sensor data from SimulIDE's Arduino Mega via a virtual serial port,
forwards it to the FastAPI backend over WebSocket, and relays commands back.

Usage:
    # Terminal 1: Create virtual serial pair
    socat -d -d pty,raw,echo=0,link=/tmp/ttyV0 pty,raw,echo=0,link=/tmp/ttyV1

    # Terminal 2: Start FastAPI
    uvicorn backend.main:app --port 8000

    # Terminal 3: Start this bridge
    python3 bridge.py --port /tmp/ttyV1

    # In SimulIDE: connect Mega's Serial to /tmp/ttyV0
"""
from __future__ import annotations

import argparse
import asyncio
import json
import sys
import serial_asyncio
import websockets


class SerialBridge:
    def __init__(self, serial_port: str, baud: int, ws_url: str):
        self.serial_port = serial_port
        self.baud = baud
        self.ws_url = ws_url
        self.reader = None
        self.writer = None

    async def run(self):
        while True:
            try:
                print(f"[BRIDGE] Opening serial port: {self.serial_port} @ {self.baud} baud")
                self.reader, self.writer = await serial_asyncio.open_serial_connection(
                    url=self.serial_port, baudrate=self.baud
                )
                print(f"[BRIDGE] Serial port open.")

                print(f"[BRIDGE] Connecting WebSocket to {self.ws_url} ...")
                async with websockets.connect(self.ws_url, ping_interval=20, ping_timeout=10) as ws:
                    print(f"[BRIDGE] WebSocket connected!")
                    print(f"[BRIDGE] ✓ Bridge active. Forwarding data...\n")

                    await asyncio.gather(
                        self._serial_to_ws(ws),
                        self._ws_to_serial(ws),
                    )
            except (websockets.ConnectionClosed, ConnectionRefusedError) as e:
                print(f"[BRIDGE] WebSocket error: {e}. Reconnecting in 3s...")
                await asyncio.sleep(3)
            except Exception as e:
                print(f"[BRIDGE] Error: {e}. Retrying in 3s...")
                await asyncio.sleep(3)

    async def _serial_to_ws(self, ws):
        """Read CSV lines from Mega, parse, and send as JSON to FastAPI."""
        while True:
            try:
                line = await asyncio.wait_for(self.reader.readline(), timeout=10)
            except asyncio.TimeoutError:
                continue
            text = line.decode("utf-8", errors="ignore").strip()

            if not text:
                continue

            # Skip non-CSV lines (status messages, boot text)
            if text.startswith("[") or text.startswith("=") or text.startswith(" "):
                print(f"[MEGA→] {text}")
                continue

            parts = text.split(",")
            if len(parts) != 4:
                print(f"[MEGA→] (non-CSV) {text}")
                continue

            try:
                data = {
                    "voltage": float(parts[0]),
                    "current": float(parts[1]),
                    "temperature": float(parts[2]),
                    "humidity": float(parts[3]),
                }
            except ValueError:
                print(f"[MEGA→] (bad data) {text}")
                continue

            payload = json.dumps(data)
            await ws.send(payload)

            v, i, t, h = data["voltage"], data["current"], data["temperature"], data["humidity"]
            print(f"[MEGA→WS] V={v:.1f}V  I={i:.1f}A  T={t:.1f}°C  H={h:.1f}%")

    async def _ws_to_serial(self, ws):
        """Receive server responses and forward commands to Mega."""
        last_action = None
        async for message in ws:
            try:
                resp = json.loads(message)
            except json.JSONDecodeError:
                continue

            action = resp.get("action", "NONE")
            anomaly = resp.get("anomaly", False)
            reason = resp.get("reason", "")

            if action == "SHED_ALL":
                cmd = "CMD:SHED_ALL\n"
                if action != last_action:
                    print(f"[WS→MEGA] ⚠ SHED_ALL: {reason}")
            elif action == "SHED_P3":
                cmd = "CMD:SHED_P3\n"
                if action != last_action:
                    print(f"[WS→MEGA] ⚡ SHED_P3: {reason}")
            else:
                cmd = "CMD:NORMAL\n"
                if action != last_action:
                    print(f"[WS→MEGA] ✓ Normal")

            if action != last_action:
                try:
                    self.writer.write(cmd.encode("utf-8"))
                    await self.writer.drain()
                except (serial_asyncio.serial.SerialException, OSError) as e:
                    print(f"[BRIDGE] Serial write error: {e}")
                    raise
                last_action = action


async def main():
    parser = argparse.ArgumentParser(description="SimulIDE ↔ FastAPI Serial Bridge")
    parser.add_argument("--port", default="/tmp/ttyV1",
                        help="Virtual serial port (default: /tmp/ttyV1)")
    parser.add_argument("--baud", type=int, default=9600,
                        help="Baud rate (default: 9600)")
    parser.add_argument("--ws-url", default="ws://localhost:8000/ws/esp32",
                        help="FastAPI WebSocket URL")
    args = parser.parse_args()

    bridge = SerialBridge(args.port, args.baud, args.ws_url)
    await bridge.run()


if __name__ == "__main__":
    asyncio.run(main())
