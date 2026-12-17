# ELPA Smart Grid AI Platform

An end-to-end IoT grid health monitoring, deterministic load-shedding, and AI-assisted telemetry platform built on an **Arduino Mega 2560 + ESP32** edge gateway, a **FastAPI + SQLite** safety governor, and a **React + Leaflet + Recharts** operations console.

<p align="center">
  <img src="docs/assets/dashboard-preview.png" alt="ELPA Smart Grid Operations Console — Telemetry trends, safety governor, and relay control" width="100%" />
</p>

<!-- TODO: add physical hardware wiring / prototype photo at docs/assets/hardware-prototype.jpg -->

---

## Problem & Approach

Low-voltage distribution feeders and microgrids are vulnerable to under/over-voltage swings, over-current surges, and thermal transformer stress. Purely threshold-based alarms lack fleet context and trend visibility, while delegating physical relay trips directly to an LLM introduces unacceptable latency and non-determinism.

This platform separates **deterministic protection** from **AI interpretation**:

1. **Edge Acquisition & Local Actuation (`firmware/`)**: An Arduino Mega 2560 samples voltage (`ZMPT101B` / pot), current (`ACS712` / pot), and temperature every `2000 ms`, transmits CSV packets (`voltage,current,temperature,humidity`) at `9600` baud, and actuates two active-LOW load relays, an RGB status LED, an active buzzer, and a 16×2 HD44780 LCD.
2. **Deterministic Safety Governor (`backend/app/analytics.py`, `backend/main.py`)**: Evaluates every reading against per-system voltage/current/temperature limits with linear ambient-temperature current derating, enforces staged shedding (`NONE` → `SHED_P3` → `SHED_ALL`), and holds a server-side shed latch until an operator manually resets the system.
3. **AI Risk Scoring & Fleet Operations Console (`backend/app/agent.py`, `src/main.tsx`)**: Computes rolling fluctuation/ramp features, health (`0–100`) and risk (`0.00–1.00`) scores, and operator summaries (via OpenRouter when `OPENROUTER_API_KEY` is configured, with a deterministic local fallback), presented on a map-first React console.

---

## System Architecture

```mermaid
flowchart LR
    subgraph Edge["Edge Layer (5V Logic — Arduino Mega 2560)"]
        S["Sensors / SimulIDE Pots<br/>A0: Voltage (ZMPT101B)<br/>A1: Current (ACS712)<br/>A2: Temp (+ auto-cal)"]
        M["Mega Firmware<br/>hardware_mega.ino / mega_sim.ino<br/>2000ms CSV @ 9600 baud"]
        ACT["Local Actuators<br/>D7: Relay 1 (P3 Water Heater)<br/>D8: Relay 2 (P2 Cooling Unit)<br/>D9-D11: RGB LED · D12: Buzzer · LCD 16x2"]
        S --> M
        M --> ACT
    end

    subgraph Transport["Gateway / Bridge Layer"]
        ESP["Hardware Mode:<br/>ESP32 (GPIO16/17 Serial2)<br/>1N4148 Diode + 10k Pull-up<br/>Wi-Fi WebSocket"]
        BR["Simulation Mode:<br/>bridge.py (pyserial-asyncio)<br/>Virtual PTY (/tmp/ttyV1 or /dev/tnt1)"]
    end

    subgraph Backend["FastAPI Intelligence & Safety Stack (backend/)"]
        WS["WS /ws/esp32<br/>+ Shed Latch State"]
        GOV["Safety Governor (analytics.py)<br/>Threshold Checks + Thermal Derating<br/>NONE / SHED_P3 / SHED_ALL"]
        AI["Analytics & Agent (agent.py)<br/>Features, Health/Risk Score<br/>Local Agent / OpenRouter LLM"]
        DB[("SQLite (db.py)<br/>readings, systems, safety_limits,<br/>incidents, ai_insights, notifications")]
        WS --> GOV
        GOV --> WS
        WS --> AI
        GOV --> DB
        AI --> DB
    end

    subgraph Frontend["Operations Console (src/main.tsx)"]
        UI["React 19 + Vite<br/>Leaflet Map · Recharts Waveforms<br/>Safety Limit Editor · Grid AI Chat · CSV Export"]
    end

    M -- "Serial1 TX/RX (CSV / CMD:*)" --> ESP
    M -. "Serial0 (SimulIDE)" .-> BR
    ESP -- "JSON over WS" --> WS
    BR -- "JSON over WS" --> WS
    DB -- "REST (/systems, /admin/areas, /ai/chat)" --> UI
```

---

## Key Features & Verified Specs

### Hardware & Firmware (`firmware/`)
- **Dual-mode Mega 2560 firmware**: `hardware_mega.ino` (real sensors on `Serial1` to ESP32 + USB debug on `Serial0`) and `mega_sim.ino` (SimulIDE potentiometers mapped to `150–280 V`, `0–8 A`, `15–55 °C`, `60%` humidity on `Serial0`).
- **ADC & Signal Conditioning (`hardware_mega.ino`)**:
  - Internal `1.1 V` bandgap `readVcc()` supply calibration (`ADMUX`).
  - Two-pass DC-center-tracking RMS voltage sampling (`readVoltageRMS`, 200 samples, `sensitivity = 0.00194`) with a `> 40 V` spike re-read guard.
  - 1000-sample RMS current sensing (`readCurrentRMS`, `sensitivity = 0.021`, `< 0.2 A` noise floor clamp).
  - Boot-time temperature offset auto-calibration (`tempOffset` averaged over 200 samples).
- **ESP32 Gateway (`firmware/esp32/hardware_esp32/hardware_esp32.ino`)**: Connects over Wi-Fi to `WS /ws/esp32`, parses `Serial2` CSV from the Mega, forwards JSON payloads every `2000 ms`, and relays `CMD:NORMAL`, `CMD:SHED_P3`, and `CMD:SHED_ALL` back to the Mega.

### Deterministic Safety Governor & Analytics (`backend/app/`)
- **Default Safety Envelope (`DEFAULT_LIMITS`)**:
  - Voltage: `180.0 – 260.0 V`
  - Current: `<= 4.5 A` (linearly derated starting above `30.0 °C` down to `0.70×` at `45.0 °C`)
  - Temperature: `<= 40.0 °C`
- **Staged Load-Shedding State Machine**:
  - `NONE` (`GREEN`): Within all limits → Relay 1 `ON`, Relay 2 `ON`.
  - `SHED_P3` (`YELLOW` / `WARNING`): Single-axis breach (under/over-voltage, over-current, or high temperature) → Relay 1 `OFF` (Priority 3 Water Heater), Relay 2 `ON` (Priority 2 Cooling Unit).
  - `SHED_ALL` (`RED` / `CRITICAL`): Simultaneous over-current and high temperature (`Transformer stress`) → Relay 1 `OFF`, Relay 2 `OFF`.
- **Server-Side Shed Latching (`backend/main.py`)**: Prevents automatic relay restoration after a `SHED_P3` or `SHED_ALL` trip until an operator explicitly triggers `POST /systems/{system_id}/reset`.
- **Feature Engineering & Scoring (`analytics.py`)**: Computes 20-sample `voltage_fluctuation` (`pstdev`), `current_ramp_rate`, `temperature_rise_rate`, `average_current`, `predicted_current_60s`, `health_score` (`0–100`), and `risk_score` (`0.00–1.00`).
- **AI Grid Assistant (`agent.py`, `POST /ai/chat`)**: Grounds responses in `computed_briefing` aggregates for any selected system or fleet window; uses OpenRouter when `OPENROUTER_API_KEY` is provided and falls back to deterministic local summaries when offline.

### Operations Console (`src/main.tsx`)

| Fleet Map View | System Telemetry & Safety Console |
|---|---|
| ![Fleet Map Preview](docs/assets/fleet-map-preview.png) | ![Dashboard Preview](docs/assets/dashboard-preview.png) |

- **Map-first fleet selection**: Interactive Leaflet map with service area boundaries (`Addis Central`, `Bole Industrial`, `Akaki-Kality`), live status cards, and search by system ID/name/area.
- **Time-windowed telemetry**: `last_10_minutes`, `daily`, `weekly`, `monthly`, and `year_to_date` views across multi-series Recharts waveforms (`Voltage`, `Current`, `Temperature`, calculated `Power kW`) with a Normal/Warning/Critical state strip.
- **Role-based access (`auth.py`)**: PBKDF2-SHA256 (`120,000` iterations) + HMAC-SHA256 bearer tokens (`12 h` expiry). Admins can create multi-system customers with a map coordinate picker and tune per-system safety limits (`PATCH /systems/{id}/safety-limits`); clients can monitor assigned systems and export CSV reports (`GET /systems/{id}/export.csv`).

### Verification & Benchmark Status

| Check / Metric | Observed Result | Notes |
|---|---|---|
| Backend unit tests (`tests/test_backend.py`) | **12 / 12 passed** (`4.86 s`) | Covers seeded profiles, `SHED_ALL` / `SHED_P3`, thermal derating, per-system limits, live-to-mock projection, time ranges, CSV export |
| Frontend production build (`npm run build`) | **Passed** (`tsc && vite build`, 2241 modules) | Zero TypeScript or Vite bundling errors |
| Hardware round-trip latency (Mega → WS → Relay) | `<!-- TODO: add metric -->` | Unmeasured on physical bench in repo |
| Sensor calibration error vs. reference meter | `<!-- TODO: add metric -->` | Unmeasured on physical bench in repo |
| Anomaly / risk scoring evaluation on real fault traces | `<!-- TODO: add metric -->` | Only deterministic unit scenarios currently in repo |
| ESP32 WebSocket soak uptime & packet drop rate | `<!-- TODO: add metric -->` | Unmeasured in repo |

---

## Circuit & Simulation Assets

| Hardware Architecture (Cirkit Designer) | SimulIDE & Bench Mode (Cirkit Designer) |
|---|---|
| ![Complete Hardware Wiring](docs/assets/circuit-diagram.png) | ![SimulIDE Bench Mode Wiring](docs/assets/simulide-bench-schematic.png) |

<p align="center">
  <img src="docs/assets/simulide-vs-cirkit-montage.png" alt="SimulIDE & Legacy vs. Cirkit Designer Schematics Comparison" width="90%" />
</p>

- **Cirkit Designer source files** (vector-exported & firmware-verified): [`docs/hardware/cirkit/smart_grid_hardware.ckt`](docs/hardware/cirkit/smart_grid_hardware.ckt) ([online project](https://app.cirkitdesigner.com/project/569104bd-429b-413c-b443-6694629da7a3)) and [`docs/hardware/cirkit/smart_grid_simulation.ckt`](docs/hardware/cirkit/smart_grid_simulation.ckt) ([online project](https://app.cirkitdesigner.com/project/9def2dac-4fdd-4abe-8b7f-991a054a4ace)), plus the CAD walkthrough highlight reel [`docs/assets/cirkit-workflow-montage.mp4`](docs/assets/cirkit-workflow-montage.mp4).
- **SimulIDE circuit files**: [`simulation/final.sim1`](simulation/final.sim1) and [`simulation/basic_ckt.sim1`](simulation/basic_ckt.sim1) (loading compiled `.hex` firmware; reference capture in [`docs/assets/simulide-circuit.png`](docs/assets/simulide-circuit.png)).
- Detailed wiring, macOS/Linux simulation steps, hardware bring-up phases, and the full architecture write-up are documented in [`docs/technical-report.pdf`](docs/technical-report.pdf), [`docs/hardware/implementation.md`](docs/hardware/implementation.md), [`docs/SIMULATION_SETUP.md`](docs/SIMULATION_SETUP.md), [`docs/MACOS_SIMULATION_SETUP.md`](docs/MACOS_SIMULATION_SETUP.md), and [`docs/TESTING_GUIDE.md`](docs/TESTING_GUIDE.md).

---

## Tech Stack

| Layer | Technologies |
|---|---|
| **Embedded & Sim** | Arduino Mega 2560 (C++, `LiquidCrystal`), ESP32 (`WiFi`, `WebSocketsClient`, `ArduinoJson`), SimulIDE, Wokwi |
| **Bridge & Backend** | Python 3.12+, FastAPI, Uvicorn, Pydantic v2, `websockets`, `pyserial-asyncio`, SQLite |
| **Frontend** | React 19, TypeScript 5.7, Vite 6, Recharts 2.15, Leaflet / React-Leaflet, Lucide React |
| **AI / Analytics** | Deterministic safety governor & rolling feature scoring, OpenRouter Chat Completions API (optional) |

---

## Quickstart & Reproducibility

### 1. Environment Variables (Optional)

The backend loads `.env` at the repo root if present (see [`backend/app/config.py`](backend/app/config.py)). All variables have working local defaults:

| Variable | Default | Purpose |
|---|---|---|
| `GRID_DB_PATH` | `data/grid_demo.sqlite3` | SQLite database path |
| `GRID_JWT_SECRET` | `dev-grid-secret-change-me` | HMAC signing secret for auth tokens (override in non-local setups) |
| `OPENROUTER_API_KEY` | `""` | Optional API key for LLM insights and Grid AI chat |
| `OPENROUTER_BASE_URL` | `https://openrouter.ai/api/v1` | OpenRouter-compatible chat completions endpoint |
| `OPENROUTER_MODEL` | `liquid/lfm-2.5-1.2b-instruct:free` | Model identifier used by `agent.py` |
| `VITE_API_BASE_URL` | `http://localhost:8000` | Backend base URL for the Vite frontend (`src/main.tsx`) |

### 2. Start Backend & Frontend

```bash
# Terminal 1 — Backend (Python 3.12+)
pip install -r requirements.txt
uvicorn backend.main:app --host 0.0.0.0 --port 8000

# Terminal 2 — Frontend (Node.js)
npm install
npm run dev
```

Open `http://localhost:5173` and sign in with the seeded demo accounts (from [`backend/app/seed.py`](backend/app/seed.py)):
- **Admin**: `admin@elpa.local` / `admin123`
- **Client**: `client@client.local` / `client123`

### 3. Run the SimulIDE Serial Bridge (Optional)

```bash
# Create virtual serial pair (Linux/macOS with socat)
socat -d -d pty,raw,echo=0,link=/tmp/ttyV0 pty,raw,echo=0,link=/tmp/ttyV1

# Connect SimulIDE Serial Port to /tmp/ttyV0, then run:
python3 bridge.py --port /tmp/ttyV1 --baud 9600 --ws-url ws://localhost:8000/ws/esp32
```

### 4. Run Tests & Production Build

```bash
python3 -m unittest discover -s tests -v
npm run build
```

---

## Project Structure

```text
smart_grid_system/
├── backend/
│   ├── main.py                 # FastAPI app, REST endpoints, WS /ws/esp32, shed latching
│   └── app/
│       ├── agent.py            # Local risk/event insights + OpenRouter LLM summary & chat
│       ├── analytics.py        # Safety governor, thermal current derating, rolling features, health/risk
│       ├── auth.py             # PBKDF2-SHA256 hashing and HMAC bearer token auth
│       ├── config.py           # Env configuration and SQLite path
│       ├── db.py               # SQLite connection context manager
│       ├── demo_profiles.py    # Seeded fleet history profile labels
│       ├── schema.py           # Pydantic request/state schemas
│       ├── seed.py             # Demo database schema & deterministic scenario generator
│       └── services.py         # Core business logic, chat briefing builder, CSV export
├── firmware/
│   ├── esp32/
│   │   ├── hardware_esp32/     # ESP32 Serial2 ↔ WebSocket gateway firmware
│   │   ├── sketch/             # Wokwi / simulation ESP32 sketch
│   │   ├── diagram.json        # Wokwi board definition
│   │   └── libraries.txt       # Required ESP32 libraries (WebSockets, ArduinoJson)
│   ├── mega_hardware/          # Arduino Mega 2560 hardware firmware (RMS V/I + auto-cal temp)
│   └── mega_sim/               # Arduino Mega 2560 SimulIDE firmware + prebuilt .hex
├── simulation/
│   ├── final.sim1              # Full SimulIDE circuit schematic
│   ├── basic_ckt.sim1          # Early prototype SimulIDE schematic
│   └── assets/                 # Component artwork referenced by final.sim1
├── src/
│   ├── main.tsx                # React 19 operations console (map, charts, governor, AI chat)
│   ├── styles.css              # UI styling
│   └── vite-env.d.ts
├── docs/
│   ├── technical-report.pdf    # Full technical report (methodology, hardware, evaluation)
│   ├── assets/                 # README screenshots, circuit diagram, and visual checklist
│   ├── hardware/
│   │   ├── cirkit/             # Reproducible Cirkit Designer (.ckt) hardware & bench schematics
│   │   └── implementation.md
│   ├── SIMULATION_SETUP.md
│   ├── MACOS_SIMULATION_SETUP.md
│   ├── TESTING_GUIDE.md
│   ├── FEATURE_CHECKLIST.md
│   ├── FUTURE_WORK.md
│   └── usecase.md
├── tests/
│   └── test_backend.py         # 12 backend unit tests
├── bridge.py                   # Virtual serial ↔ WebSocket bridge replacing ESP32 in simulation
├── requirements.txt            # Python dependencies
├── package.json                # Frontend dependencies and Vite scripts
├── vite.config.ts              # Dev server proxy & port config
└── LICENSE                     # MIT License
```

---

## License

Licensed under the [MIT License](LICENSE).
