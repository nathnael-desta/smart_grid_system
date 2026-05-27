# SimulIDE Simulation Setup Guide

## Prerequisites

- **SimulIDE** (standalone binary in ~/Applications/SimulIDE_1.1.0-SR2_Lin64)
- **arduino-cli** (for compiling firmware)
- **tty0tty** kernel module (for virtual serial ports)
- **Python 3** with `pyserial-asyncio` and `websockets`
- **uvicorn** and **fastapi**

Install Python dependencies:
```bash
pip install fastapi uvicorn pyserial-asyncio websockets
```

## Step-by-Step Startup

You need **4 terminals** open.

### Terminal 1: Load the tty0tty kernel module

```bash
sudo insmod ~/Applications/tty0tty/module/tty0tty.ko
sudo chmod 666 /dev/tnt0 /dev/tnt1
```

Verify the ports exist:
```bash
ls -la /dev/tnt0 /dev/tnt1
```

### Terminal 2: Start the FastAPI backend

```bash
cd ~/code/final_year_project
uvicorn backend.main:app --host 0.0.0.0 --port 8000
```
changer
### Terminal 3: Start the Python bridge

```bash
cd ~/code/final_year_project
python3 bridge.py --port /dev/tnt1
```

### Terminal 4: Compile firmware (only needed after code changes)

```bash
cd ~/code/final_year_project
arduino-cli compile --fqbn arduino:avr:mega firmware/mega/simulation_mega.ino --output-dir firmware/mega/sim_build

```

### SimulIDE Setup

1. Open SimulIDE:
   ```bash
   ~/Applications/SimulIDE_1.1.0-SR2_Lin64/simulide --no-sandbox
   ```

2. Load your circuit file

3. Right-click the Mega -> **Load firmware** -> select:
   ```
   ~/code/final_year_project/firmware/mega/build/mega.ino.hex
   ```

4. On the Serial Port component, set the port to:
   ```
   /dev/tnt0
   ```
   Baud rate: **9600**

5. Press **Play** to start the simulation

## Circuit Wiring Summary

| Component | Mega Pin | Notes |
|---|---|---|
| Pot 1 (Voltage) | A0 | Outer pins to 5V & GND, wiper to A0 |
| Pot 2 (Current) | A1 | Outer pins to 5V & GND, wiper to A1 |
| Pot 3 (Temperature) | A2 | Outer pins to 5V & GND, wiper to A2 |
| Relay Ch1 coil | 5V + D7 | Active-LOW: coil between 5V and pin, NO contacts to load |
| Relay Ch2 coil | 5V + D8 | Active-LOW: coil between 5V and pin, NO contacts to load |
| Relay Ch1 switch | 5V (COM) → Lamp 1 → Neutral | Water Heater (Priority 3, shed first) |
| Relay Ch2 switch | 5V (COM) → Lamp 2 → Neutral | AC Unit (Priority 2, shed on critical) |
| RGB LED Red | D9 | 220 ohm resistor, common cathode to GND |
| RGB LED Green | D10 | 220 ohm resistor, common cathode to GND |
| RGB LED Blue | D11 | 220 ohm resistor, common cathode to GND |
| Buzzer | D12 | Negative to GND |
| LCD RS | D2 | Hd44780 register select |
| LCD EN | D3 | Hd44780 enable |
| LCD D4 | D4 | Hd44780 data bit 4 |
| LCD D5 | D5 | Hd44780 data bit 5 |
| LCD D6 | D6 | Hd44780 data bit 6 |
| LCD D7 | D13 | Hd44780 data bit 7 |
| LCD RW | GND | Write mode only |
| LCD VCC | 5V | LCD power |
| LCD GND | GND | LCD ground |
| Serial Port TX | Pin 0 (RX0) | Data from bridge to Mega |
| Serial Port RX | Pin 1 (TX0) | Data from Mega to bridge |

## System States

The system has three operating states based on anomaly detection thresholds:

### NORMAL (Green LED)

- **Meaning**: All sensor values are within safe operating range.
- **Thresholds**: Voltage 180-260V, Current < 4.5A, Temperature < 40°C
- **Actions**: Both relays ON (all loads powered), green LED on, no buzzer.
- **Backend log**: `[GREEN] NORMAL`
- **Pot positions**: A0 ~middle (50%), A1 below half, A2 below half

### WARNING / SHED_P3 (Yellow LED = Red + Green)

- **Meaning**: One or more thresholds exceeded, but NOT the critical combination. The system sheds the lowest-priority load as a precaution.
- **Triggers**: Any single anomaly — under-voltage (<180V), over-voltage (>260V), over-current (>4.5A), or high temperature (>40°C) — but NOT both current and temperature together.
- **Actions**: Relay 1 OFF (Priority 3 load shed, e.g. water heater), Relay 2 stays ON (Priority 2 load kept), yellow LED (red + green both on), short buzzer beep + periodic reminder every 10s.
- **Backend log**: `[YELLOW] WARNING → SHED_P3: <reason>`
- **Pot positions to trigger**:
  - A0 all the way down (150V, under-voltage), A1 and A2 low
  - OR A1 past 60% (>4.5A), A2 low
  - OR A2 past 65% (>40°C), A1 low

### CRITICAL / SHED_ALL (Red LED)

- **Meaning**: Transformer stress detected — both high current draw AND high ambient temperature. This is dangerous and requires immediate load shedding.
- **Triggers**: Current > 4.5A AND Temperature > 40°C simultaneously (regardless of voltage).
- **Actions**: Both relays OFF (all non-essential loads shed), red LED only, buzzer beep + periodic reminder every 10s.
- **Backend log**: `[RED] CRITICAL → SHED_ALL: <reason>`
- **Pot positions to trigger**: A1 past 60% AND A2 past 65% (both high at the same time)

### Recovery

- **Meaning**: Conditions return to normal after a warning or critical event.
- **Actions**: Both relays restored to ON, green LED, buzzer off.
- **How to trigger**: Turn all pots back to safe ranges (A0 to middle, A1 and A2 to half or below).

### Anomaly Detection Thresholds

| Parameter | Safe Range | Anomaly Trigger |
|---|---|---|
| Voltage | 180V - 260V | < 180V (under) or > 260V (over) |
| Current | 0A - 4.5A | > 4.5A (over-current) |
| Temperature | 15°C - 40°C | > 40°C (high temp) |
| Critical combo | — | Current > 4.5A AND Temp > 40°C |

## Data Flow

```
Potentiometers -> Mega ADC -> CSV via Serial
    -> /dev/tnt0 -> tty0tty -> /dev/tnt1
    -> Python Bridge (bridge.py)
    -> WebSocket -> FastAPI Backend (backend/main.py)
    -> Anomaly Detection -> Response
    -> WebSocket -> Bridge -> Serial -> Mega
    -> Relay/LED/Buzzer actuation
```

## Restart Order

When reloading firmware or restarting the simulation, always follow this order:

1. Stop the simulation in SimulIDE
2. Restart the bridge (`Ctrl+C`, run again)
3. Reload firmware in SimulIDE
4. Press Play

If things look stuck (commands not reaching the Mega, no `[STATUS]` lines in bridge output), restart the bridge.

## Troubleshooting

- **"Module tty0tty not found"**: Run `sudo insmod ~/Applications/tty0tty/module/tty0tty.ko`
- **"Cannot Open Port"**: Make sure `chmod 666 /dev/tnt0 /dev/tnt1` was run after loading the module
- **Bridge connect/disconnect loop**: Restart the bridge — the serial port needs a fresh connection each time
- **Commands not reaching Mega**: Restart the bridge. The serial connection gets stale after simulation restarts.
- **No data flowing**: Check that Mega TX0 (pin 1) goes to Serial Port RX, and Mega RX0 (pin 0) goes to Serial Port TX
- **SimulIDE can't see /dev/tnt0**: Make sure you ran `chmod 666 /dev/tnt0 /dev/tnt1` and launch SimulIDE with `--no-sandbox`
- **tty0tty module lost after reboot**: The module must be reloaded after every reboot with `sudo insmod`
- **"Repeated event" warnings in SimulIDE**: Harmless — caused by rapid serial traffic through the Serial Port component. Does not affect functionality.
- **Lamps don't light up**: Check lamp rated voltage in properties (should be ~5V). Remove any series resistors — lamps don't need them.
