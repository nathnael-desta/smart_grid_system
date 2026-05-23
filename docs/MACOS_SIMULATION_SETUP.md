# Smart Grid Simulation Setup (macOS)

Guide for running the SimulIDE-based smart grid simulation on macOS, with notes on integrating a multi-user dashboard.

---

## Architecture Overview

```
                        SimulIDE (Mega 2560)
                              |
                         /dev/ttysXXX
                          (via socat)
                              |
                        Python Bridge
                         (bridge.py)
                              |
                         WebSocket
                              |
                     FastAPI Backend        ──>  Dashboard (future)
                    (backend/main.py)             |
                         |                   Role-based views:
                   Anomaly Detection          - Admin (full control)
                         |                    - Operator (monitoring)
                   Control Commands           - Viewer (read-only)
                         |
                      WebSocket
                         |
                    Bridge -> Serial -> Mega
                         |
              Relays / LED / Buzzer / LCD
```

### Data Flow

1. Three potentiometers in SimulIDE simulate voltage, current, and temperature sensors
2. The Mega reads ADC values, maps them to real-world units, and sends CSV over serial (`voltage,current,temp,humidity`)
3. `socat` creates a virtual serial port pair linking SimulIDE to the Python bridge
4. The bridge forwards readings as JSON over WebSocket to the FastAPI backend
5. The backend runs anomaly detection and returns a control action (`NORMAL`, `SHED_P3`, `SHED_ALL`)
6. The bridge writes the command back to serial, the Mega actuates relays/LED/buzzer accordingly

---

## Prerequisites

| Dependency | Purpose |
|---|---|
| **Homebrew** | macOS package manager |
| **Python 3.10+** | Backend, bridge |
| **socat** | Virtual serial port pairs (replaces Linux `tty0tty`) |
| **SimulIDE 1.1.0+** | Circuit simulation |

### Install system dependencies

```bash
brew install socat
```

### Install Python packages

```bash
pip3 install fastapi uvicorn pyserial-asyncio websockets
```

### SimulIDE

Download from [simulide.com](https://www.simulide.com) and place in `/Applications`. The firmware hex is pre-built, so `arduino-cli` is not required unless you modify the Mega source.

#### Unsandboxing SimulIDE (required for serial port access)

macOS App Sandbox blocks SimulIDE from accessing virtual serial ports. You must re-sign the app with unrestricted entitlements.

Create an entitlements file:

```bash
cat << 'EOF' > /tmp/entitlements.plist
<?xml version="1.0" encoding="UTF-8"?>
<!DOCTYPE plist PUBLIC "-//Apple//DTD PLIST 1.0//EN"
  "http://www.apple.com/DTDs/PropertyList-1.0.dtd">
<plist version="1.0">
<dict>
    <key>com.apple.security.app-sandbox</key>
    <false/>
    <key>com.apple.security.device.serial</key>
    <true/>
    <key>com.apple.security.files.user-selected.read-write</key>
    <true/>
    <key>com.apple.security.cs.disable-library-validation</key>
    <true/>
    <key>com.apple.security.cs.allow-unsigned-executable-memory</key>
    <true/>
</dict>
</plist>
EOF
```

Re-sign:

```bash
sudo codesign --force --options runtime --sign - \
  --entitlements /tmp/entitlements.plist /Applications/SimulIDE.app
```

You only need to do this once (or again after SimulIDE updates).

---

## Running the Simulation

You need **four processes** running simultaneously. Open four terminal tabs or use a terminal multiplexer.

### Terminal 1 &mdash; Virtual Serial Ports

```bash
socat -d -d pty,raw,echo=0,link=/tmp/ttyV0 pty,raw,echo=0,link=/tmp/ttyV1
```

This creates a linked pair: data written to `/tmp/ttyV0` appears on `/tmp/ttyV1` and vice versa. Note the actual `/dev/ttysXXX` device paths printed in the output &mdash; you may need these for SimulIDE if it does not accept symlinks.

Leave this running. If socat exits, the bridge and SimulIDE serial connection both break.

### Terminal 2 &mdash; FastAPI Backend

```bash
cd /path/to/smart_grid_system
uvicorn backend.main:app --host 0.0.0.0 --port 8000
```

Verify it started:

```bash
curl http://localhost:8000/status
```

Endpoints:

| Route | Method | Description |
|---|---|---|
| `/` | GET | Health check |
| `/status` | GET | Current grid state, reading count, connected devices |
| `/ws/esp32` | WebSocket | Device data channel (used by the bridge) |

### Terminal 3 &mdash; Serial Bridge

```bash
cd /path/to/smart_grid_system
python3 bridge.py --port /tmp/ttyV1
```

The bridge connects to the backend WebSocket at `ws://localhost:8000/ws/esp32` and waits for serial data. You should see `[WS] Connected` once the backend accepts the connection.

Optional flags:

| Flag | Default | Description |
|---|---|---|
| `--port` | `/dev/tnt1` | Serial port path |
| `--baud` | `9600` | Baud rate |
| `--ws-url` | `ws://localhost:8000/ws/esp32` | Backend WebSocket URL |

### Terminal 4 / SimulIDE &mdash; Load the Circuit

1. Open SimulIDE from `/Applications`
2. **File > Open Circuit** &rarr; `simulation/final.sim1`
3. Right-click the **Arduino Mega** &rarr; **Load Firmware** &rarr; select `firmware/mega/build/mega.ino.hex`
4. Click the **Serial Port** component properties and set:
   - **Port:** `/tmp/ttyV0` (or the `/dev/ttysXXX` path printed by socat)
   - **Baud Rate:** `9600`
5. Press **Play**

---

## Verifying the System

Once all four processes are running and the simulation is playing:

### Bridge output (Terminal 3)

You should see lines like:

```
[MEGA->WS] V=230.5V  I=1.2A  T=28.0°C  H=60.0%
```

### Backend status

```bash
curl -s http://localhost:8000/status | python3 -m json.tool
```

Returns current voltage, current, temperature, anomaly flags, and relay states.

### Triggering States

Adjust the potentiometers in SimulIDE to move between states:

| State | How to Trigger | LED | Relays |
|---|---|---|---|
| **NORMAL** | All pots near midpoint (V~230, I<4.5, T<40) | Green | Both ON |
| **WARNING (SHED_P3)** | Turn A0 fully down (under-voltage <180V), OR A1 past 60% (over-current >4.5A), OR A2 past 65% (high temp >40C) | Yellow (R+G) | Relay 1 OFF, Relay 2 ON |
| **CRITICAL (SHED_ALL)** | A1 past 60% AND A2 past 65% simultaneously (over-current + high temp) | Red | Both OFF |
| **Recovery** | Return all pots to safe ranges | Green | Both ON |

---

## Anomaly Detection Thresholds

| Parameter | Safe Range | Anomaly Trigger |
|---|---|---|
| Voltage | 180V &ndash; 260V | < 180V (under) or > 260V (over) |
| Current | 0A &ndash; 4.5A | > 4.5A |
| Temperature | 15&deg;C &ndash; 40&deg;C | > 40&deg;C |
| Critical combo | &mdash; | Current > 4.5A **AND** Temperature > 40&deg;C |

---

## Circuit Wiring Reference

| Component | Mega Pin | Notes |
|---|---|---|
| Pot 1 (Voltage) | A0 | Outer pins to 5V & GND, wiper to A0 |
| Pot 2 (Current) | A1 | Outer pins to 5V & GND, wiper to A1 |
| Pot 3 (Temperature) | A2 | Outer pins to 5V & GND, wiper to A2 |
| Relay Ch1 coil | 5V + D7 | Active-LOW, NO contacts to load (water heater) |
| Relay Ch2 coil | 5V + D8 | Active-LOW, NO contacts to load (AC unit) |
| RGB LED Red | D9 | 220 ohm resistor, common cathode to GND |
| RGB LED Green | D10 | 220 ohm resistor |
| RGB LED Blue | D11 | 220 ohm resistor |
| Buzzer | D12 | Negative to GND |
| LCD RS/EN/D4-D7 | D2/D3/D4-D6,D13 | Hd44780 16x2, RW tied to GND |
| Serial TX | Pin 1 (TX0) | Mega to Serial Port component RX |
| Serial RX | Pin 0 (RX0) | Serial Port component TX to Mega |

---

## Restart Procedure

When firmware changes or the simulation gets stuck:

1. **Stop** the simulation in SimulIDE
2. **Restart the bridge** (Ctrl+C in Terminal 3, run again)
3. **Reload firmware** in SimulIDE (right-click Mega > Load Firmware)
4. **Press Play**

If socat died, restart it first (Terminal 1), then the bridge.

---

## Troubleshooting

| Problem | Fix |
|---|---|
| SimulIDE can't see `/tmp/ttyV0` | Use the raw `/dev/ttysXXX` path from socat output instead |
| Bridge shows no data | Check Mega TX0 (pin 1) connects to Serial Port RX, and Mega RX0 (pin 0) to Serial Port TX |
| Bridge connect/disconnect loop | Restart the bridge &mdash; serial state gets stale after simulation restarts |
| socat exits immediately | Something else claimed the PTY. Restart socat, then the bridge |
| Commands not reaching Mega | Restart the bridge. Always restart bridge before restarting the simulation |
| `codesign` permission denied | Run with `sudo` |
| Lamps don't light | Set lamp rated voltage to ~5V in properties. Remove any series resistors |

---

## Sensor Value Mapping (Firmware)

The Mega maps raw 10-bit ADC readings to real-world units:

```
Voltage:     map(ADC, 0, 1023, 1500, 2800) / 10.0   -> 150V to 280V
Current:     map(ADC, 0, 1023, 0, 80)      / 10.0   -> 0A to 8A
Temperature: map(ADC, 0, 1023, 150, 550)   / 10.0   -> 15C to 55C
Humidity:    fixed at 60.0%
```

This means:
- Pot at 0% &rarr; minimum value (150V, 0A, 15C)
- Pot at 50% &rarr; midpoint (215V, 4A, 35C)
- Pot at 100% &rarr; maximum value (280V, 8A, 55C)

---

## Dashboard Integration (Next Phase)

The backend already exposes the data needed for a multi-user, role-based dashboard:

### Available Data Sources

- **`GET /status`** &mdash; poll for current grid state (voltage, current, temperature, anomaly flags, relay states, reading count)
- **`WS /ws/esp32`** &mdash; real-time WebSocket stream of every reading and response

### Planned Clearance Levels

| Role | Access | Capabilities |
|---|---|---|
| **Admin** | Full | View all data, configure thresholds, override relay commands, manage users |
| **Operator** | Monitoring + limited control | View real-time data, acknowledge warnings, trigger manual load shed |
| **Viewer** | Read-only | View live dashboard, historical data, and system status |

### Backend Changes Needed

The current backend has no authentication. To support role-based access:

1. **User authentication** &mdash; add JWT-based auth to FastAPI (e.g., `python-jose` + `passlib`)
2. **Role middleware** &mdash; decorate endpoints with role checks (`admin`, `operator`, `viewer`)
3. **Separate WebSocket channels** &mdash; `/ws/dashboard` for frontend clients (read-only stream), `/ws/esp32` remains for the device bridge
4. **Command authorization** &mdash; only `admin` and `operator` roles can send override commands
5. **Data persistence** &mdash; store readings in a database (SQLite/PostgreSQL) for historical queries
6. **Audit logging** &mdash; log who triggered manual overrides and when

### Frontend Stack Options

The backend uses CORS-enabled FastAPI, so any frontend framework works:

- **React + Tailwind** &mdash; build a responsive dashboard with real-time charts (recharts/visx)
- **Next.js** &mdash; SSR for initial load, WebSocket for live updates
- Connect to `ws://localhost:8000/ws/dashboard` for live sensor feeds
- Use `GET /status` for initial state on page load

### Data Points Available for Dashboard

```json
{
  "voltage": 230.5,
  "current": 1.2,
  "temperature": 28.0,
  "humidity": 60.0,
  "anomaly_flags": {
    "under_voltage": false,
    "over_voltage": false,
    "over_current": false,
    "high_temperature": false
  },
  "relay_states": {
    "relay1": "ON",
    "relay2": "ON"
  },
  "system_state": "NORMAL",
  "readings_count": 142
}
```
