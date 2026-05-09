# Testing Guide — Smart Grid Health Monitor

## Relay Configuration

The 2-channel relay module is **active-LOW**:
- **LOW** signal = relay activated = load ON (through NO contacts)
- **HIGH** signal = relay deactivated = load OFF

Loads are wired to the **NO (Normally Open)** contacts. In SimulIDE, coil is wired between **5V and the Mega pin** (not pin and GND) to simulate active-LOW behavior.

## Restart Order

When reloading firmware or restarting simulation, always:
1. Stop SimulIDE simulation
2. Restart the bridge (`Ctrl+C`, run again)
3. Reload firmware hex in SimulIDE
4. Press Play

## Pre-Test Checklist

Before starting, verify all four services are running:

- [ ] tty0tty module loaded (`ls /dev/tnt0 /dev/tnt1`)
- [ ] FastAPI backend running (`uvicorn backend.main:app --host 0.0.0.0 --port 8000`)
- [ ] Bridge running (`python3 bridge.py --port /dev/tnt1`)
- [ ] SimulIDE running, firmware loaded, serial port connected to `/dev/tnt0`

## Test 1: Boot Sequence

**Action:** Press Play in SimulIDE with all pots at middle position (~50%).

**Expected:**
- [ ] LCD shows "Grid Monitor / Starting..." for 1 second
- [ ] LCD switches to sensor readings and "NORM 1:ON  2:ON"
- [ ] RGB LED turns green
- [ ] Both relay lamps (Water Heater + AC Unit) are on
- [ ] Bridge terminal shows `[MEGA→] === Grid Health Monitor ===`
- [ ] Bridge terminal shows `[MEGA→WS] V=xxx I=xxx T=xxx H=60.0%`
- [ ] Backend terminal shows `[GREEN] NORMAL`

## Test 2: Normal Operation

**Action:** Set pots to safe values:
- A0 (voltage): ~50% (gives ~215V, within 180-260V range)
- A1 (current): ~25% (gives ~2A, below 4.5A threshold)
- A2 (temperature): ~25% (gives ~25°C, below 40°C threshold)

**Expected:**
- [ ] LCD line 1: `V:215 I:2.0 T:25`
- [ ] LCD line 2: `NORM 1:ON  2:ON`
- [ ] RGB LED: green
- [ ] Both lamps: on
- [ ] Buzzer: silent
- [ ] Bridge: `[WS→MEGA] ✓ Normal`
- [ ] Backend: `[GREEN] NORMAL`

## Test 3: Warning — Under-Voltage (SHED_P3)

**Action:** Turn A0 (voltage pot) all the way down. Keep A1 and A2 low.

**Expected:**
- [ ] LCD line 1: `V:150 I:2.0 T:25`
- [ ] LCD line 2: `WARN 1:OFF 2:ON`
- [ ] RGB LED: yellow (red + green both on)
- [ ] Lamp 1 (Water Heater): OFF
- [ ] Lamp 2 (AC Unit): stays ON
- [ ] Buzzer: short beep, then reminder beep every 10 seconds
- [ ] Bridge: `[WS→MEGA] ⚡ SHED_P3: Under-voltage: 150.0V (min 180.0V)`
- [ ] Backend: `[YELLOW] WARNING → SHED_P3: Under-voltage...`

## Test 4: Warning — Over-Current (SHED_P3)

**Action:** Set A0 to middle (normal voltage). Turn A1 (current pot) past 60%. Keep A2 low.

**Expected:**
- [ ] LCD line 1: `V:215 I:5.6 T:25`
- [ ] LCD line 2: `WARN 1:OFF 2:ON`
- [ ] RGB LED: yellow
- [ ] Lamp 1 (Water Heater): OFF
- [ ] Lamp 2 (AC Unit): stays ON
- [ ] Buzzer: short beep, then reminder every 10s
- [ ] Bridge: `[WS→MEGA] ⚡ SHED_P3: Over-current: 5.6A (max 4.5A)`

## Test 5: Warning — High Temperature (SHED_P3)

**Action:** Set A0 to middle, A1 low. Turn A2 (temperature pot) past 65%.

**Expected:**
- [ ] LCD line 1: `V:215 I:2.0 T:42`
- [ ] LCD line 2: `WARN 1:OFF 2:ON`
- [ ] RGB LED: yellow
- [ ] Lamp 1 (Water Heater): OFF
- [ ] Lamp 2 (AC Unit): stays ON
- [ ] Buzzer: short beep, then reminder every 10s
- [ ] Bridge: `[WS→MEGA] ⚡ SHED_P3: High temp: 42.0°C (max 40.0°C)`

## Test 6: Critical — Transformer Stress (SHED_ALL)

**Action:** Turn A1 (current) past 60% AND A2 (temperature) past 65% at the same time. A0 can be anything.

**Expected:**
- [ ] LCD line 1: `V:xxx I:5.6 T:42`
- [ ] LCD line 2: `CRIT 1:OFF 2:OFF`
- [ ] RGB LED: red only
- [ ] Lamp 1 (Water Heater): OFF
- [ ] Lamp 2 (AC Unit): OFF
- [ ] Buzzer: beep, then reminder beep every 10 seconds
- [ ] Bridge: `[WS→MEGA] ⚠ SHED_ALL: ... CRITICAL: Transformer stress — high load + ambient heat`
- [ ] Backend: `[RED] CRITICAL → SHED_ALL: ...`

## Test 7: Recovery — Return to Normal

**Action:** From critical state, turn A1 and A2 back to low (~25%). Set A0 to middle.

**Expected:**
- [ ] LCD line 2: `NORM 1:ON  2:ON`
- [ ] RGB LED: green
- [ ] Both lamps: ON (loads restored)
- [ ] Buzzer: silent
- [ ] Bridge: `[WS→MEGA] ✓ Normal`
- [ ] Backend: `[GREEN] NORMAL`

## Test 8: Manual Switch Override

**Action:** While system is in NORMAL state, toggle switch_2 (Water Heater switch) to OFF manually.

**Expected:**
- [ ] Lamp 1 goes off (manually disconnected)
- [ ] System still shows NORMAL (the Mega doesn't know about the manual switch)
- [ ] Toggle switch back on, lamp restores

This tests that manual overrides work independently of the automation.

## Test 9: Over-Voltage (SHED_P3)

**Action:** Turn A0 (voltage pot) all the way up. Keep A1 and A2 low.

**Expected:**
- [ ] LCD line 1: `V:280 I:2.0 T:25`
- [ ] LCD line 2: `WARN 1:OFF 2:ON`
- [ ] RGB LED: yellow
- [ ] Bridge: `[WS→MEGA] ⚡ SHED_P3: Over-voltage: 280.0V (max 260.0V)`

## Test 10: Full Demo Scenario

Run through this sequence to simulate a real-world event:

1. **Start normal** — all pots at safe values. Both lamps on, green LED.
   "The transformer is operating normally. All loads are powered."

2. **Gradual current rise** — slowly turn A1 up past 60%.
   "Load demand is increasing on the grid..."
   Lamp 1 goes off, yellow LED.
   "The system detected over-current and shed the water heater to reduce strain."

3. **Temperature also rises** — turn A2 past 65% while A1 is still high.
   "The transformer is overheating under sustained load..."
   Lamp 2 also goes off, red LED, buzzer sounds.
   "Critical condition — all non-essential loads shed to protect the transformer."

4. **Conditions improve** — turn A1 and A2 back to low.
   "Load has decreased and temperature is dropping..."
   Both lamps restore, green LED.
   "System recovered. All loads automatically restored."

## Troubleshooting

| Problem | Check |
|---|---|
| No data flowing | Serial Port connected to /dev/tnt0? Baud 9600? TX→RX0, RX→TX0? |
| Bridge connect/disconnect loop | Restart bridge, ensure only one instance running |
| LED wrong color | Verify RGB LED pin wiring: R→D9, G→D10, B→D11 |
| LCD blank | Check RS→D2, EN→D3, D4-D6→D4-D6, D7→D13, RW→GND |
| Relays not clicking | Active-LOW: coil between 5V and D7/D8 (not between pin and GND) |
| Lamps not responding to relay | Check switch side: 5V→COM, NO→lamp→Neutral. Check lamp voltage rating (~5V) |
| Buzzer stays on | Firmware might be old, recompile and reload hex |
| Commands not reaching Mega | Restart the bridge. Check for [MEGA→] [STATUS] lines in bridge output |
| State stuck after changing pots | Restart the bridge — serial connection may be stale |
