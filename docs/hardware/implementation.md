# Hardware Implementation Guide

Step-by-step guide to go from the current state (Mega + ESP32 ping-pong working) to the full working system matching the SimulIDE simulation.

## Team Structure

- **Hardware team (you):** Builds real hardware that produces identical output to the simulation
- **Software team:** Works on the backend/AI using the simulation as source of truth
- **Rule:** Simulation and hardware must output the same data format and respond to the same commands. Any change to one must be mirrored in the other.

## Firmware Files

Two copies of the Mega firmware, identical except for the mode selection:

- `firmware/mega/simulation_mega.ino` — `#define MODE_SIMULATION` (for SimulIDE)
- `firmware/mega/hardware_mega.ino` — `#define MODE_HARDWARE` (for real hardware)

When you change one, apply the same change to the other. The mode switch only affects which serial port is used — all logic, outputs, and data formats are identical.

## Current State

- Arduino Mega and ESP32 communicate via Serial1 (Mega TX1=18, RX1=19)
- 1N4148 diode level shifter for 5V→3.3V on TX line
- 10kΩ pullup on ESP32 GPIO16
- ESP32 creates WiFi hotspot and runs a TCP server (ping-pong test)
- SimulIDE simulation fully working with all components
- FastAPI backend running on PC

## Target State

- Mega reads 3 sensors (pots for now, real sensors later)
- Mega controls relays, RGB LED, buzzer, LCD
- Mega sends sensor CSV over Serial1 to ESP32
- ESP32 forwards data via WebSocket to FastAPI backend on PC
- Backend detects anomalies and sends commands back
- ESP32 forwards commands back to Mega via Serial2
- Mega actuates outputs based on commands

## Pin Map (Real Hardware)

| Pin | Component | Notes |
|---|---|---|
| A0 | Voltage sensor (pot or ZMPT101B) | Analog input |
| A1 | Current sensor (pot or ACS712) | Analog input |
| A2 | Temperature sensor (pot) | Analog input (replaced by DHT11 on D22 later) |
| D0 (RX0) | USB Serial (debug) | To PC via USB |
| D1 (TX0) | USB Serial (debug) | To PC via USB |
| D2 | LCD RS | Hd44780 |
| D3 | LCD EN | Hd44780 |
| D4 | LCD D4 | Hd44780 |
| D5 | LCD D5 | Hd44780 |
| D6 | LCD D6 | Hd44780 |
| D7 | Relay Ch1 coil | Active-LOW, Priority 3 (water heater) |
| D8 | Relay Ch2 coil | Active-LOW, Priority 2 (AC unit) |
| D9 | RGB LED Red | 220Ω resistor |
| D10 | RGB LED Green | 220Ω resistor |
| D11 | RGB LED Blue | 220Ω resistor |
| D12 | Buzzer | Positive pin |
| D13 | LCD D7 | Hd44780 |
| D18 (TX1) | ESP32 GPIO16 (RX2) | Through 1N4148 diode, 10kΩ pullup to 3.3V |
| D19 (RX1) | ESP32 GPIO17 (TX2) | Direct wire |
| D22 | DHT11 data (later) | 10kΩ pullup to 5V |

---

## Phase 1: Mega Firmware + Pots Only

At this point, only connect **3 potentiometers** to the Mega (A0, A1, A2 with 5V and GND). No other components yet — the firmware runs fine without them.

### Step 1.1: Compile

```bash
cd ~/code/final_year_project
arduino-cli compile --fqbn arduino:avr:mega firmware/mega/hardware_mega.ino --output-dir firmware/mega/build
```

Should compile with no errors.

### Step 1.2: Upload and test — Serial Monitor only

1. Connect 3 pots to Mega: each pot outer pins to 5V and GND, wipers to A0, A1, A2
2. Upload the firmware to the Mega via USB
3. Open Arduino IDE Serial Monitor at 9600 baud
4. Do NOT connect the ESP32 yet

**What you should see:**
```
=== Grid Health Monitor - Mega (HARDWARE) ===
Serial1 -> ESP32, Serial0 -> USB Debug
Sensor inputs: A0=Voltage, A1=Current, A2=Temperature
[TX1] 215.0,2.0,25.0,60.0
[TX1] 215.0,2.0,25.0,60.0
```

You'll also see garbled `[RX1]` lines — this is normal. Pin 19 (RX1) has nothing connected, so it picks up electrical noise. These are ignored safely since they don't match any CMD: string.

**Test:** Turn each pot — the values in `[TX1]` should change.

**Pass criteria:**
- USB Serial Monitor shows `[TX1]` lines every 2 seconds
- Turning pots changes the values
- No crashes

### Step 1.3: Test Serial1 loopback

1. Use a jumper wire to connect Mega pin 18 (TX1) to pin 19 (RX1) — this loops the data back
2. Watch the Arduino IDE Serial Monitor

**What you should see:**
```
[TX1] 215.0,2.0,25.0,60.0
[RX1] 215.0,2.0,25.0,60.0
[TX1] 215.0,2.0,25.0,60.0
[RX1] 215.0,2.0,25.0,60.0
```

The garbled `[RX1]` lines should stop — now you get clean looped-back data. The CSV doesn't match any CMD: string, so it's ignored safely.

**Pass criteria:**
- Both `[TX1]` and `[RX1]` lines appear with matching clean data
- Mega does NOT crash, hang, or change state

**After testing:** Remove the jumper wire.

### Step 1.4: Verify simulation still works (optional)

Compile `simulation_mega.ino`, load the hex into SimulIDE, start the bridge and backend. Quick test to confirm simulation still works identically.

You have separate files so you don't need to toggle anything — just compile the right one for the right context.

---

## Phase 2: ESP32 Receives Mega Data

You already have Mega↔ESP32 serial working from the ping-pong test. Now verify it works with the real firmware's CSV output.

### Step 2.1: Create ESP32 serial receive test sketch

Create a new sketch in Arduino IDE (or a new file). This is a temporary test — just reads Serial2 and prints to USB:

```cpp
#define RX2_PIN 16
#define TX2_PIN 17

void setup() {
    Serial.begin(115200);
    Serial2.begin(9600, SERIAL_8N1, RX2_PIN, TX2_PIN);
    Serial.println("ESP32: Waiting for Mega data on Serial2...");
}

void loop() {
    if (Serial2.available()) {
        String line = Serial2.readStringUntil('\n');
        line.trim();
        if (line.length() > 0) {
            Serial.print("[FROM MEGA] ");
            Serial.println(line);
        }
    }
}
```

### Step 2.2: Verify wiring

You already have this from ping-pong, but double-check:

| From | To | Notes |
|---|---|---|
| Mega pin 18 (TX1) | 1N4148 diode cathode (stripe side) | Blocks 5V HIGH from Mega TX1; conducts on 0V LOW |
| 1N4148 diode anode | ESP32 GPIO16 (RX2) | 10kΩ pullup from GPIO16 to 3.3V (holds HIGH/idle at 3.3V) |
| ESP32 GPIO17 | Mega pin 19 (RX1) | Direct wire |
| Mega GND | ESP32 GND | Common ground — essential |

### Step 2.3: Upload and test

1. Make sure the Mega has the hardware-mode firmware from Phase 1 uploaded
2. Upload the test sketch from Step 2.1 to the ESP32
3. Open **two** serial monitors:
   - Mega: Arduino IDE Serial Monitor at 9600 baud
   - ESP32: second monitor at 115200 baud (use `screen /dev/ttyUSB1 115200` or a second Arduino IDE instance)

**What you should see on the ESP32 monitor:**
```
ESP32: Waiting for Mega data on Serial2...
[FROM MEGA] === Grid Health Monitor - Mega (HARDWARE) ===
[FROM MEGA] Serial1 -> ESP32, Serial0 -> USB Debug
[FROM MEGA] Sensor inputs: A0=Voltage, A1=Current, A2=Temperature
[FROM MEGA] 215.0,2.0,25.0,60.0
[FROM MEGA] 215.0,2.0,25.0,60.0
```

**Test:** Turn a pot on the Mega — the values on the ESP32 monitor should change.

**Pass criteria:**
- ESP32 receives CSV data from the Mega every ~2 seconds
- No garbled characters (if garbled: check baud rate is 9600, check diode orientation, check GND connection)
- Changing pots on the Mega changes values on the ESP32

**Troubleshooting:**
- Garbled text → baud rate mismatch or diode wired backwards
- No data at all → check TX1→diode→GPIO16 wiring, check common GND
- Intermittent data → check 10kΩ pullup on GPIO16

---

## Phase 3: ESP32 Sends Commands to Mega

### Step 3.1: Create ESP32 bidirectional test sketch

Replace the ESP32 sketch with this version that reads data AND sends test commands every 10 seconds:

```cpp
#define RX2_PIN 16
#define TX2_PIN 17

unsigned long lastCmd = 0;
int cmdCycle = 0;

void setup() {
    Serial.begin(115200);
    Serial2.begin(9600, SERIAL_8N1, RX2_PIN, TX2_PIN);
    Serial.println("ESP32: Bidirectional test — data + commands");
}

void loop() {
    // Read from Mega
    if (Serial2.available()) {
        String line = Serial2.readStringUntil('\n');
        line.trim();
        if (line.length() > 0) {
            Serial.print("[FROM MEGA] ");
            Serial.println(line);
        }
    }

    // Send a test command every 10 seconds
    // Cycles: NORMAL → SHED_P3 → SHED_ALL → NORMAL → ...
    if (millis() - lastCmd > 10000) {
        lastCmd = millis();
        cmdCycle = (cmdCycle + 1) % 3;
        if (cmdCycle == 0) {
            Serial2.println("CMD:NORMAL");
            Serial.println("[SENT] CMD:NORMAL");
        } else if (cmdCycle == 1) {
            Serial2.println("CMD:SHED_P3");
            Serial.println("[SENT] CMD:SHED_P3");
        } else {
            Serial2.println("CMD:SHED_ALL");
            Serial.println("[SENT] CMD:SHED_ALL");
        }
    }
}
```

### Step 3.2: Connect output components to the Mega

Now connect the actuators so you can see the commands working:

**RGB LED:**
- Red pin → 220Ω resistor → Mega D9
- Green pin → 220Ω resistor → Mega D10
- Blue pin → 220Ω resistor → Mega D11
- Common cathode → GND

**Buzzer:**
- Positive (+) → Mega D12
- Negative (−) → GND

**2-Channel Relay Module:**

Control side (right-side header pins):
- VCC → Mega 5V
- GND → Mega GND
- IN1 → Mega D7 (Relay 1 — Priority 3 load, water heater)
- IN2 → Mega D8 (Relay 2 — Priority 2 load, AC unit)
- Keep the power select jumper in place (connects JD-VCC to VCC)

Load side (left-side screw terminals — per relay):
- COM → power source (e.g. 5V supply for testing, or mains live for real loads)
- NO → load (bulb, appliance) → back to power return

Active-LOW: IN pin LOW = relay ON (NO connects to COM), IN pin HIGH = relay OFF

**LCD (Hd44780 1602A) — optional for this step, add if you have it:**

| LCD Pin | Name | Connects To |
|---|---|---|
| 1 | VSS | GND |
| 2 | VDD/VCC | +5V |
| 3 | V0/VO | 10kΩ pot wiper (or 1kΩ resistor to GND for fixed contrast) |
| 4 | RS | Mega D2 |
| 5 | R/W | GND (write mode only) |
| 6 | EN | Mega D3 |
| 7-10 | D0-D3 | Leave disconnected (4-bit mode) |
| 11 | D4 | Mega D4 |
| 12 | D5 | Mega D5 |
| 13 | D6 | Mega D6 |
| 14 | D7 | Mega D13 |
| 15 | A/LED+ | +5V through 220Ω resistor (backlight) |
| 16 | K/LED- | GND (backlight) |

### Step 3.3: Upload and test

1. Upload the command test sketch to the ESP32
2. Watch both serial monitors
3. **Watch the Mega's physical outputs**

**What happens every 10 seconds:**

| Time | Command Sent | Mega LED | LCD Line 2 | Relay 1 | Relay 2 | Buzzer |
|---|---|---|---|---|---|---|
| 0-10s | CMD:NORMAL | Green | NORM 1:ON  2:ON | ON | ON | Silent |
| 10-20s | CMD:SHED_P3 | Yellow (R+G) | WARN 1:OFF 2:ON | OFF (clicks) | ON | Short beep |
| 20-30s | CMD:SHED_ALL | Red | CRIT 1:OFF 2:OFF | OFF | OFF (clicks) | Beep |
| 30-40s | CMD:NORMAL | Green | NORM 1:ON  2:ON | ON (both click) | ON | Silent |

**What you should see on Mega USB monitor:**
```
[TX1] 215.0,2.0,25.0,60.0
[RX1] CMD:NORMAL
[STATUS] NORMAL — Both relays ON
[TX1] 215.0,2.0,25.0,60.0
[RX1] CMD:SHED_P3
[STATUS] WARNING — Relay 1 (P3 load) OFF
```

**What you should see on ESP32 monitor:**
```
[FROM MEGA] 215.0,2.0,25.0,60.0
[SENT] CMD:NORMAL
[FROM MEGA] [STATUS] NORMAL — Both relays ON
[SENT] CMD:SHED_P3
[FROM MEGA] [STATUS] WARNING — Relay 1 (P3 load) OFF
```

**Pass criteria:**
- All three commands produce the correct physical response
- LED changes: green → yellow → red → green
- Relays click on/off at correct times
- LCD updates with each state change
- Buzzer beeps on WARN and CRIT transitions

**If commands don't reach the Mega:**
- Check ESP32 GPIO17 → Mega pin 19 (RX1) wire
- Make sure common GND is connected
- Check that you uploaded `hardware_mega.ino` (not `simulation_mega.ino`)

---

## Phase 4: ESP32 Connects to WiFi

### Step 4.1: Decide WiFi topology

The ESP32 and your PC must be on the **same network**. Three options:

**Option A — Existing WiFi router (recommended):**
Both PC and ESP32 connect to the same router.

**Option B — PC creates a hotspot:**
```bash
nmcli device wifi hotspot ifname wlan0 ssid "GridMonitor" password "gridpass123"
```
ESP32 connects to this hotspot.

**Option C — Phone hotspot:**
Create a hotspot on your phone. Both PC and ESP32 connect to it.

### Step 4.2: Find your PC's IP address

On your PC:
```bash
hostname -I
```

Note the IP (e.g., `192.168.1.100`). You need this for the ESP32 firmware.

### Step 4.3: Create WiFi connection test sketch

Create a quick test sketch on the ESP32 — only tests WiFi, nothing else:

```cpp
#include <WiFi.h>

const char* ssid = "YOUR_WIFI_NAME";
const char* password = "YOUR_WIFI_PASS";

void setup() {
    Serial.begin(115200);
    Serial.println("\n--- WiFi Connection Test ---");
    Serial.printf("Connecting to: %s\n", ssid);

    WiFi.begin(ssid, password);
    int attempts = 0;
    while (WiFi.status() != WL_CONNECTED) {
        delay(500);
        Serial.print(".");
        attempts++;
        if (attempts > 30) {
            Serial.println("\nFailed! Check SSID/password.");
            return;
        }
    }
    Serial.printf("\nConnected! IP: %s\n", WiFi.localIP().toString().c_str());
}

void loop() { delay(1000); }
```

### Step 4.4: Upload and test

1. Change `ssid` and `password` to your actual WiFi credentials
2. Upload to ESP32
3. Open serial monitor at 115200

**What you should see:**
```
--- WiFi Connection Test ---
Connecting to: YourWiFiName
........
Connected! IP: 192.168.1.105
```

**Pass criteria:**
- ESP32 gets an IP address
- You can ping it from your PC: `ping 192.168.1.105`

**Note on switching PCs:** The ESP32 doesn't care which device hosts the hotspot or which PC runs the backend — only the SSID, password, and backend IP matter. If you switch from one PC to another (e.g., Linux laptop to Mac), you need to update the `WS_HOST` IP in the ESP32 firmware (Phase 5) and re-upload. Find the IP with `hostname -I` (Linux) or `ipconfig getifaddr en0` (Mac).

**Troubleshooting:**
- "Failed!" → check SSID/password (case-sensitive)
- Won't connect → make sure it's a 2.4GHz network (ESP32 doesn't support 5GHz)

---

## Phase 5: ESP32 WebSocket to FastAPI Backend

### Step 5.0: Install ESP32 libraries

The ESP32 sketch requires two libraries not included by default. Install via Arduino IDE (Sketch → Include Library → Manage Libraries) or CLI:

```bash
arduino-cli lib install "WebSockets"
arduino-cli lib install "ArduinoJson"
```

### Step 5.1: Start the FastAPI backend

On your PC:
```bash
cd ~/code/final_year_project
uvicorn backend.main:app --host 0.0.0.0 --port 8000
```

`--host 0.0.0.0` is critical — without it, the backend only listens on localhost and the ESP32 can't reach it.

**Verify:** Open browser on your PC → `http://localhost:8000/` → should show `{"service": "Grid Health Monitor", "status": "running"}`

### Step 5.2: Update ESP32 firmware config

Open `firmware/esp32/sketch.ino`. Change these lines near the top:

```cpp
const char* WIFI_SSID     = "test";               // Phone hotspot name
const char* WIFI_PASSWORD  = "twentyone";          // Phone hotspot password
const char* WS_HOST = "10.142.166.151";            // Your PC's IP on the hotspot
const int   WS_PORT = 8000;
const char* WS_PATH = "/ws/esp32";
```

Keep simulation mode ON for now:
```cpp
bool simulationMode = true;
```

This lets you test the WiFi+WebSocket connection without needing the Mega.

### Step 5.3: Upload and test WebSocket

1. Make sure your PC is connected to the "test" hotspot
2. FastAPI backend running on PC with `--host 0.0.0.0`
3. Upload the updated `sketch.ino` to the ESP32
4. Open ESP32 serial monitor at 115200

**What you should see on ESP32:**
```
========================================
  Smart Grid Monitor - ESP32 Gateway
========================================

Connecting to WiFi: test........
WiFi connected! IP: 10.142.166.12
Connecting WebSocket to 10.142.166.151:8000/ws/esp32
[WS] Connected to ws://10.142.166.151:8000/ws/esp32
[TX] {"voltage":228.5,"current":1.2,"temperature":26.3,"humidity":57.8}
[WS] Received: {"status":"ok","readings_count":1,...}
```

**What you should see on FastAPI terminal:**
```
[+] Device connected: esp32-xxxxx
[GREEN] NORMAL
[GREEN] NORMAL
```

The ESP32 sends simulated data, the backend responds — the WebSocket link works.

**Pass criteria:**
- ESP32 connects to WiFi
- WebSocket connection established (no "Disconnected" messages)
- Simulated data flows to backend
- Backend responds with `[GREEN] NORMAL`

**Troubleshooting:**
- "WebSocket Disconnected" → check PC IP address, make sure backend is running with `--host 0.0.0.0`
- Can't connect to WiFi → check credentials, check 2.4GHz
- Connection refused → check firewall on PC: `sudo ufw allow 8000`
- PC IP changed → re-run `ip -4 addr show wlp4s0` (Linux) or `ipconfig getifaddr en0` (Mac) and update `WS_HOST`
- Garbled text on ESP32 serial monitor → switch baud rate to 74880 briefly, then switch back to 115200. This clears the ESP32 bootloader output that can corrupt the serial buffer

---

## Phase 6: Real Mega Data Through ESP32 to Backend

### Step 6.1: Disable simulation mode

In `firmware/esp32/sketch.ino`, change:
```cpp
bool simulationMode = false;
```

### Step 6.2: Fix the ESP32 loop for reliable serial reading

The existing `loop()` in `sketch.ino` only reads Serial2 inside the send interval check, which can miss data. Replace the `loop()` function with this improved version:

```cpp
// Add these globals near the top (after existing globals):
float megaVoltage = 0, megaCurrent = 0, megaTemp = 0, megaHumidity = 0;
bool megaHasData = false;

// Replace the existing loop() with:
void loop() {
    webSocket.loop();

    // Continuously read Serial2 from Mega, keep latest CSV
    while (Serial2.available()) {
        String csv = Serial2.readStringUntil('\n');
        csv.trim();
        if (csv.length() > 0 && csv.indexOf(',') > 0) {
            float v, c, t, h;
            if (parseMegaCSV(csv, v, c, t, h)) {
                megaVoltage = v;
                megaCurrent = c;
                megaTemp = t;
                megaHumidity = h;
                megaHasData = true;
            }
        }
    }

    // Send at interval
    if (wsConnected && megaHasData && (millis() - lastSendTime > SEND_INTERVAL)) {
        lastSendTime = millis();

        JsonDocument doc;
        doc["voltage"] = round(megaVoltage * 10) / 10.0;
        doc["current"] = round(megaCurrent * 10) / 10.0;
        doc["temperature"] = round(megaTemp * 10) / 10.0;
        doc["humidity"] = round(megaHumidity * 10) / 10.0;

        String payload;
        serializeJson(doc, payload);

        webSocket.sendTXT(payload);
        Serial.printf("[TX] %s\n", payload.c_str());
    }
}
```

You can delete the `getSimulatedData()` function and the simulation variables (`simVoltage`, `simCurrent`, etc.) since they're no longer needed. Or leave them — they won't hurt anything.

### Step 6.3: Upload and test

1. FastAPI backend running on PC
2. Mega has hardware-mode firmware uploaded (from Phase 1)
3. Upload updated ESP32 firmware
4. Open all three monitors: Mega USB, ESP32 USB, FastAPI terminal

**Test:** Turn a pot on the Mega. The value should appear in the FastAPI terminal within a few seconds.

**What you should see on FastAPI terminal:**
```
[+] Device connected: esp32-xxxxx
[GREEN] NORMAL
[GREEN] NORMAL
```

Pot values from the Mega should match what the backend logs.

**Pass criteria:**
- Real pot values from the Mega appear in the backend logs
- Changing pots changes the backend readings
- Data path confirmed: Mega pots → ADC → Serial1 → ESP32 → WebSocket → FastAPI

---

## Phase 7: Full Round-Trip — Commands Flow Back

### Step 7.1: No code changes needed

The ESP32's `webSocketEvent` handler (already in `sketch.ino`) forwards server commands to Serial2:
- `SHED_ALL` → `Serial2.println("CMD:SHED_ALL")`
- `SHED_P3` → `Serial2.println("CMD:SHED_P3")`
- else → `Serial2.println("CMD:NORMAL")`

The Mega's `processCommand()` already handles these commands.

### Step 7.2: Run the full test sequence

This is the same test sequence from `docs/TESTING_GUIDE.md`, but on real hardware:

1. **All pots at ~50%** (safe values)
   - Expected: Green LED, both relays ON, LCD: `NORM 1:ON  2:ON`
   - Backend: `[GREEN] NORMAL`

2. **Turn A0 all the way down** (under-voltage)
   - Expected: Yellow LED, relay 1 OFF, LCD: `WARN 1:OFF 2:ON`, buzzer beep
   - Backend: `[YELLOW] WARNING → SHED_P3: Under-voltage`

3. **Return A0 to middle. Turn A1 past 60%** (over-current)
   - Expected: Yellow LED, relay 1 OFF
   - Backend: `[YELLOW] WARNING → SHED_P3: Over-current`

4. **Turn A1 past 60% AND A2 past 65%** (current + temperature)
   - Expected: Red LED, both relays OFF, LCD: `CRIT 1:OFF 2:OFF`, buzzer
   - Backend: `[RED] CRITICAL → SHED_ALL`

5. **Return all pots to ~50%**
   - Expected: Green LED, both relays ON, LCD: `NORM 1:ON  2:ON`
   - Backend: `[GREEN] NORMAL`

**Pass criteria:** All five scenarios produce correct outputs on LED, relays, LCD, buzzer, and backend logs.

**THIS IS THE MAJOR MILESTONE.** The simulation is now running on real hardware with pots. Everything after this is replacing pots with real sensors.

---

## Phase 8: Replace Pots with Real Sensors (one at a time)

### Step 8.1: Replace voltage pot with ZMPT101B + pot attenuator

**Wiring:**
- ZMPT101B input side: connected to AC mains (through dimmer if available)
- ZMPT101B VCC → Mega 5V
- ZMPT101B GND → Mega GND
- ZMPT101B OUT → pot outer pin 1
- Pot wiper → Mega A0
- Pot outer pin 2 → GND

**Firmware change in `mega.ino`:**
Add this function:
```cpp
float readVoltageRMS() {
    const int samples = 200;
    const float vRef = 5.0;
    const float adcMax = 1023.0;
    const float sensitivity = 0.00194; // calibrated against 220V mains

    // First pass: find actual DC center (pot shifts bias away from 2.5V)
    long sum = 0;
    for (int i = 0; i < samples; i++) {
        sum += analogRead(VOLT_POT_PIN);
        delayMicroseconds(100);
    }
    float center = sum / (float)samples;

    // Second pass: RMS relative to actual center
    long sumSq = 0;
    for (int i = 0; i < samples; i++) {
        int raw = analogRead(VOLT_POT_PIN);
        float centered = (raw - center) * (vRef / adcMax);
        sumSq += (long)((centered * 1000) * (centered * 1000));
        delayMicroseconds(100);
    }
    float rms = sqrt(sumSq / (float)samples) / 1000.0;
    return rms / sensitivity;
}
```

**Why the dynamic center matters:** The ZMPT101B outputs an AC signal biased at ~2.5V (ADC 512). When the pot attenuates the signal, it also pulls the DC bias toward GND. With a hardcoded center of 512, the function interprets that DC shift as a huge AC signal (e.g., 1100V). The two-pass approach measures the actual DC offset first, then calculates RMS relative to it.

Replace `lastVoltage = map(rawV, 0, 1023, 1500, 2800) / 10.0;` with `lastVoltage = readVoltageRMS();`

**Test:** LCD shows real mains voltage (~220V). Turn attenuator pot → voltage reading changes. Compare with multimeter.

**Pass criteria:** Voltage reading within 10% of multimeter after calibrating the `sensitivity` constant.

### Step 8.2: Replace current pot with ACS712

**Wiring:**
- ACS712 IP+ → from power source (after dimmer)
- ACS712 IP- → to relay module COM
- ACS712 VCC → Mega 5V
- ACS712 GND → Mega GND
- ACS712 OUT → Mega A1

**Firmware change:**
Add this function:
```cpp
float readCurrentRMS() {
    const int samples = 200;
    const float vRef = 5.0;
    const float adcMax = 1023.0;
    const float sensitivity = 0.185; // 5A model; 0.100 for 20A; 0.066 for 30A
    long sumSq = 0;
    for (int i = 0; i < samples; i++) {
        int raw = analogRead(CURR_POT_PIN);
        float centered = (raw - 512) * (vRef / adcMax);
        sumSq += (long)((centered * 1000) * (centered * 1000));
        delayMicroseconds(100);
    }
    float rms = sqrt(sumSq / (float)samples) / 1000.0;
    return rms / sensitivity;
}
```

Replace `lastCurrent = map(rawI, 0, 1023, 0, 80) / 10.0;` with `lastCurrent = readCurrentRMS();`

**Test:** No load → reads ~0A. Turn on a 60W bulb through relay → reads ~0.27A.

**Pass criteria:** Current reading matches expected value for your load.

### Step 8.3: Replace temperature pot with DHT11

**Wiring:**
- DHT11 VCC → Mega 5V
- DHT11 GND → Mega GND
- DHT11 DATA → Mega D22 (with 10kΩ pullup between DATA and 5V)

D22 is used because D2 is taken by the LCD.

**Firmware changes:**

Add at top of file:
```cpp
#include <DHT.h>
#define DHT_PIN 22
#define DHT_TYPE DHT11
DHT dht(DHT_PIN, DHT_TYPE);
```

Add `float lastHumidity = 60.0;` as a global variable.

Add in `setup()`:
```cpp
dht.begin();
```

Replace the temperature/humidity reading in the sensor block:

**Before:**
```cpp
lastTemp = map(rawT, 0, 1023, 150, 550) / 10.0;
float humidity = 60.0;
```

**After:**
```cpp
float t = dht.readTemperature();
float h = dht.readHumidity();
if (!isnan(t) && !isnan(h)) {
    lastTemp = t;
    lastHumidity = h;
}
float humidity = lastHumidity;
```

Install the library:
```bash
arduino-cli lib install "DHT sensor library"
```

**Test:** LCD shows room temperature. Breathe on sensor → temp/humidity rise. Heat source near sensor → temp past 40°C threshold.

**Pass criteria:** Temperature matches a thermometer in the room (within 2°C).

---

## Phase 9: Connect Real Loads Through Relays

### Step 9.1: Test with low voltage first

Wire small 5V bulbs or LEDs through the relays using a separate 5V supply:

- 5V supply + → Relay 1 COM
- Relay 1 NO → small bulb → 5V supply -
- Same for Relay 2

**Test:** Run through NORMAL/WARN/CRIT — bulbs go on/off correctly.

### Step 9.2: Connect mains loads (SAFETY FIRST)

**Before connecting 220V AC:**
- Use proper connectors and lamp holders
- Have a master switch/power strip to kill power instantly
- Keep mains wiring separate from the Arduino side
- Never touch the mains side while powered
- Have someone nearby

**Wiring:**
```
Wall → [Dimmer] → ZMPT101B (parallel) → ACS712 (series) → Relay COM
Relay 1 NO → Switch 1 → Lamp 1 (Water Heater) → Neutral
Relay 2 NO → Switch 2 → Lamp 2 (AC Unit) → Neutral
```

**Test:** Same as Step 9.1 but with mains bulbs.

---

## Summary Checklist

| Phase | What You Connect | What You Test | Done? |
|---|---|---|---|
| 1 | 3 pots (A0, A1, A2) + Mega only | `[TX1]` lines in serial monitor, loopback | [ ] |
| 2 | ESP32 to Mega (serial wires) | CSV data appears on ESP32 monitor | [ ] |
| 3 | RGB LED, buzzer, relays, LCD to Mega | Commands cycle, LED/relay/buzzer respond | [ ] |
| 4 | ESP32 to WiFi (no new wiring) | Gets IP, pingable from PC | [ ] |
| 5 | Nothing new (software only) | ESP32 WebSocket to backend with sim data | [ ] |
| 6 | Nothing new (software only) | Real Mega pot values appear in backend | [ ] |
| 7 | Nothing new | Full round-trip: pot → backend → relay/LED | [ ] |
| 8.1 | ZMPT101B + pot attenuator on A0 | Reads ~220V, attenuator changes reading | [ ] |
| 8.2 | ACS712 on A1 (in series with loads) | Reads load current | [ ] |
| 8.3 | DHT11 on D22 | Reads room temperature | [ ] |
| 9 | Loads (bulbs) through relay switches | Bulbs on/off with state changes | [ ] |
| 10 | Standalone power (no laptop) | System runs from barrel jack adapter | [ ] |

---

## Phase 10: Standalone Power (No Laptop)

Once all code is finalized and you no longer need serial monitors for debugging:

1. Disconnect both USB cables from the laptop
2. Power the Mega via a **7-12V DC barrel jack adapter** plugged into the Mega's power jack
3. Power the ESP32 from the Mega: **Mega 5V pin → ESP32 VIN pin** (the ESP32's onboard regulator converts 5V to 3.3V)
4. GND is already shared from existing wiring

The system now runs fully standalone — Mega reads sensors, ESP32 connects to WiFi and talks to the backend, all without a laptop attached.

**Note:** You lose serial monitor access in this mode. Only switch to standalone power after everything is tested and working.

---

## Switching Between Modes

You have two separate firmware files:

- **Simulation:** Compile and upload `firmware/mega/simulation_mega.ino`
- **Hardware:** Compile and upload `firmware/mega/hardware_mega.ino`

Both files are identical except for the `#define` at the top. When you make any change to one, apply the same change to the other to keep them in sync.

The software team works with the simulation output. Your hardware must produce identical output. If you need to change sensor readings, thresholds, LCD format, or command handling — change both files.
