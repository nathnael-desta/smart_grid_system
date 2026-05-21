## Product description

Your product is a **smart AC power protection and load-shedding controller**.

It measures:

```text
1. AC mains voltage
2. Total load current
```

Then it controls relays/contactors to disconnect loads in stages:

```text
Normal condition          → all loads ON
Moderate abnormality      → non-critical loads OFF
Severe abnormality        → all loads OFF
Stable recovery condition → reconnect loads after delay
```

It is useful because **fuses and breakers only respond mainly to excessive current**. Your system can also respond to **low voltage, high voltage, unstable supply, overload trends, and load priority**.

---

# 1. Home appliance protection

## Use case

Protect household appliances from bad mains conditions.

## Example loads

Critical:

```text
Fridge
Router
Security system
Small medical device
```

Non-critical:

```text
TV
Iron
Heater
Fan
Chargers
Decorative lighting
```

## Problem

In many places, mains voltage may fluctuate:

```text
Normal: 220 V
Low:    160–190 V
High:   250–270 V
```

Low voltage can overheat motors and compressors. High voltage can damage power supplies, chargers, LED drivers, and control boards.

## Product behavior

```text
Voltage 210–240 V and current normal:
    Keep all loads ON

Voltage drops below warning limit, e.g. 190 V:
    Turn OFF non-critical loads

Voltage drops below critical limit, e.g. 170 V:
    Turn OFF everything

Voltage rises above warning limit, e.g. 245 V:
    Turn OFF non-critical loads

Voltage rises above critical limit, e.g. 260 V:
    Turn OFF everything
```

## Value

This can reduce damage from sustained voltage problems. It is especially useful for appliances with compressors, motors, or sensitive electronics.

## Important limitation

It will not protect against very fast lightning surges. For that, you still need surge protection.

---

# 2. Overload prevention for shared power lines

## Use case

Prevent too many devices from drawing excessive current from one outlet, extension line, inverter, generator, or branch circuit.

## Problem

If several devices are connected to one supply line:

```text
Heater + iron + kettle + fan + charger
```

the current can become too high.

Example:

```text
Heater:  8 A
Iron:    5 A
Kettle:  7 A
Fan:     0.5 A

Total:   20.5 A
```

If the wiring, plug, or relay is rated for 10 A or 16 A, this is unsafe.

## Product behavior

```text
Current below limit:
    Keep everything ON

Current above warning limit:
    Turn OFF non-critical loads

Current above critical limit:
    Turn OFF all outputs
```

## Value

This helps prevent overheating before the situation becomes dangerous.

## Difference from fuse

A fuse/breaker trips only when current exceeds its trip behavior. Your controller can act earlier and selectively:

```text
Fuse/breaker:
    Everything OFF after excessive fault current

Your controller:
    Non-critical loads OFF before severe overload
```

Your system is smarter, but the fuse/breaker is still mandatory.

---

# 3. Priority-based load shedding

## Use case

Keep important devices running by disconnecting less important ones first.

## Example

A small power system has limited capacity:

```text
Maximum safe current: 10 A
```

Connected equipment:

```text
Critical:
- Router
- Medical device
- Fridge

Non-critical:
- TV
- Heater
- Extra lighting
- Phone chargers
```

When current gets high, your controller removes the non-critical loads.

## Product behavior

```text
Total current normal:
    Critical ON
    Non-critical ON

Total current too high:
    Critical ON
    Non-critical OFF

Total current dangerously high:
    Critical OFF
    Non-critical OFF
```

## Value

This is useful where power capacity is limited:

```text
Small homes
Labs
Workshops
Generators
Solar inverter systems
UPS-fed systems
Temporary power setups
```

The main benefit is not only protection. It is **intelligent prioritization**.

---

# 4. Protection for generator-powered systems

## Use case

Protect loads connected to a small generator.

## Problem

Small generators often experience:

```text
Voltage sag under heavy load
Frequency instability
Overload
Startup surges
```

When too many devices are connected, generator voltage may drop. Some equipment may malfunction or draw more current.

## Product behavior

```text
Generator voltage stable:
    All loads ON

Voltage drops when heavy load starts:
    Turn OFF non-critical loads

Voltage remains bad:
    Turn OFF all loads

Voltage returns stable:
    Wait for recovery delay
    Reconnect loads gradually
```

## Value

Your product can stop users from overloading a generator and can prevent sensitive devices from operating under poor voltage conditions.

## Advanced improvement

Add staged reconnection:

```text
Step 1: critical loads ON
Wait 5 seconds
Step 2: low-power non-critical loads ON
Wait 5 seconds
Step 3: high-power loads ON only if current remains safe
```

This avoids all devices restarting at the same time.

---

# 5. Protection for inverter or solar backup systems

## Use case

Manage loads connected to a solar inverter, battery inverter, or UPS output.

## Problem

Inverter systems have limited output capacity. Overloading them can cause shutdowns, overheating, or repeated restart cycles.

## Product behavior

```text
Current near inverter limit:
    Disconnect non-critical loads

Voltage drops under load:
    Disconnect non-critical loads

Severe abnormal condition:
    Disconnect everything

Stable again:
    Reconnect after delay
```

## Value

This protects the inverter and helps keep essential devices running longer.

## Example

```text
Battery/inverter output is weak
Non-critical loads are removed
Critical loads stay powered
```

This is useful for:

```text
Solar backup systems
Small UPS systems
Off-grid cabins
Emergency power systems
```

---

# 6. Brownout protection for motors and compressors

## Use case

Protect devices that are damaged by low voltage.

## Example devices

```text
Fridge
Freezer
Air conditioner
Water pump
Compressor
Fan motor
```

## Problem

When voltage is too low, motors may fail to start properly or may draw high current. This causes heating.

Example:

```text
Normal supply: 220 V
Brownout:      160 V
```

A motor may stall or run inefficiently.

## Product behavior

```text
Voltage below safe motor limit:
    Turn OFF motor load

Voltage returns:
    Wait 3–5 minutes
    Reconnect motor load
```

## Value

This can reduce compressor/motor damage.

## Critical feature

For compressor loads, add a restart delay:

```text
After turning OFF fridge/AC/compressor:
    Wait 3–5 minutes before turning ON again
```

This prevents rapid cycling, which can damage compressors.

---

# 7. Lab equipment protection

## Use case

Protect electronics lab benches or school lab equipment.

## Problem

Students or users may connect too many loads, short something, or operate equipment during unstable mains conditions.

## Product behavior

```text
Current slightly too high:
    Disconnect accessory outlets

Voltage abnormal:
    Disconnect sensitive equipment

Severe current spike:
    Disconnect all controlled outputs
```

## Value

This is useful in:

```text
Electronics labs
University teaching labs
Repair benches
Maker spaces
Workshops
```

The controller can display:

```text
Voltage
Current
Power estimate
Status: Normal / Warning / Critical
Which relay is ON/OFF
Fault reason
```

## Important limitation

It does not replace a bench fuse, breaker, RCD/GFCI, or emergency stop.

---

# 8. Smart extension board / smart distribution box

## Use case

Turn the project into a controlled power strip or mini distribution board.

## Structure

```text
Input mains
   ↓
Fuse/breaker
   ↓
Current sensor on Live
   ↓
Multiple relay outputs
        ├── Critical output
        ├── Non-critical output 1
        ├── Non-critical output 2
        └── High-power output
```

Voltage sensor goes across:

```text
Live ↔ Neutral
```

## Product behavior

```text
Outlet group 1: always highest priority
Outlet group 2: switched off during warning
Outlet group 3: switched off first
```

## Value

This becomes more useful than a normal extension board because it can automatically protect and prioritize loads.

---

# 9. Rural or weak-grid protection

## Use case

Protect appliances in areas where grid quality is poor.

## Problem

Weak grids may have:

```text
Low voltage at peak demand
Sudden high voltage
Repeated outages
Unstable reconnection
Overloaded local transformers
```

## Product behavior

```text
Supply unstable:
    Disconnect loads

Supply returns:
    Wait until voltage is stable for 30–120 seconds

Then:
    Reconnect loads in stages
```

## Value

This protects appliances from unstable reconnection events and repeated on/off cycling.

## Example

When power returns after outage, voltage may be unstable for a short time. Your product can wait before reconnecting equipment.

---

# 10. Small business equipment protection

## Use case

Protect equipment in small shops, kiosks, offices, clinics, or small server/network rooms.

## Example loads

```text
Point-of-sale machine
Router
Mini fridge
Lights
Computer
Printer
Security camera system
```

## Product behavior

```text
Voltage/current normal:
    All loads ON

Current high:
    Turn OFF printer/heater/non-essential outputs

Voltage bad:
    Keep only essential loads ON or disconnect all
```

## Value

This reduces downtime and prevents unnecessary damage to electronics.

For small businesses, the key value is:

```text
Less equipment damage
Less unexpected shutdown
Better control over limited power capacity
```

---

# 11. Fault diagnosis and monitoring

## Use case

Use the product as a diagnostic tool, not only a protection device.

## Measurements

It can show:

```text
Mains voltage
Load current
Estimated power
Peak current
Minimum voltage
Maximum voltage
Fault history
Relay state
```

## Example events

```text
12:01 — Voltage dropped to 178 V
12:02 — Non-critical relay OFF
12:05 — Voltage recovered to 218 V
12:07 — Non-critical relay ON
```

## Value

This helps identify whether problems are caused by:

```text
Grid voltage fluctuation
Too many devices connected
One device drawing excessive current
Generator/inverter weakness
Loose connection or bad wiring
```

This is useful for troubleshooting.

---

# 12. Educational demonstration product

## Use case

Demonstrate voltage, current, power, overload, and protection concepts.

## Concepts demonstrated

```text
AC voltage measurement
Current measurement
RMS calculation
Relay control
Load shedding
Overvoltage protection
Undervoltage protection
Overcurrent protection
Control thresholds
Hysteresis
Safety systems
```

## Value

It is a good engineering project because it combines:

```text
Power electronics
Embedded systems
Sensors
Control logic
Electrical safety
Real-world protection behavior
```

---

# Product behavior examples

## Scenario 1: Too many devices connected

```text
Voltage: 220 V
Current: rises from 5 A to 13 A
Warning limit: 10 A
Critical limit: 15 A
```

Action:

```text
13 A detected
→ turn OFF non-critical loads
→ current drops to 7 A
→ critical loads continue running
```

Result:

```text
System avoids full shutdown
Wiring and supply are less stressed
```

---

## Scenario 2: Severe overload

```text
Voltage: 215 V
Current: 18 A
Critical limit: 15 A
```

Action:

```text
Turn OFF all relays
Show fault: CRITICAL OVERCURRENT
Require manual reset or timed recovery
```

Result:

```text
Stops dangerous overload condition
```

---

## Scenario 3: Low voltage

```text
Voltage drops from 220 V to 175 V
Current increases
```

Action:

```text
Turn OFF non-critical loads
If voltage remains below critical threshold:
    turn OFF everything
```

Result:

```text
Protects motors, compressors, and electronics from brownout operation
```

---

## Scenario 4: High voltage

```text
Voltage rises to 265 V
```

Action:

```text
Immediate disconnect
Wait until voltage returns to safe range
Reconnect after delay
```

Result:

```text
Protects devices from sustained overvoltage
```

---

## Scenario 5: Unstable power return after outage

```text
Power returns
Voltage jumps: 150 V → 230 V → 180 V → 220 V
```

Action:

```text
Keep relays OFF
Wait until voltage is stable for 60 seconds
Reconnect critical loads first
Reconnect non-critical loads later
```

Result:

```text
Prevents repeated equipment cycling
```

---

# What this product does better than a fuse

| Feature                    | Fuse/Breaker |                          Your product |
| -------------------------- | -----------: | ------------------------------------: |
| Overcurrent protection     |          Yes | Yes, but should not be primary safety |
| Short-circuit protection   |          Yes |          No, not reliably fast enough |
| Undervoltage protection    |           No |                                   Yes |
| Overvoltage protection     |           No |                                   Yes |
| Load prioritization        |           No |                                   Yes |
| Automatic staged shutdown  |           No |                                   Yes |
| Automatic delayed restart  |           No |                                   Yes |
| Fault display/logging      |           No |                                   Yes |
| Surge/lightning protection |           No |                     No, needs SPD/MOV |

The correct product positioning is:

```text
Fuse/breaker protects wiring from dangerous fault current.
Your product protects equipment from bad supply conditions and manages loads intelligently.
```

---

# Best final product use-case statement

Your product can be described as:

> A smart AC power monitoring and protection unit that measures mains voltage and load current, detects unsafe electrical conditions, and automatically disconnects non-critical or all loads through relays to protect equipment and prevent overload.

A more polished version:

> The system provides staged load shedding and appliance protection for homes, labs, generators, inverters, and weak-grid environments by monitoring real-time voltage and current and disconnecting loads when operating conditions become unsafe.

---

# Must-have protection logic

For a real version, include:

```text
1. Overvoltage trip
2. Undervoltage trip
3. Overcurrent warning
4. Overcurrent critical trip
5. Non-critical load shedding
6. Full shutdown
7. Recovery delay
8. Hysteresis
9. Manual reset for severe faults
10. Fault display/logging
```

Example state machine:

```text
NORMAL
  ↓
WARNING
  ↓
LOAD_SHED
  ↓
CRITICAL_SHUTDOWN
  ↓
RECOVERY_WAIT
  ↓
NORMAL
```

---

# Major safety warning for product design

Your Arduino should not be the only safety protection.

You still need:

```text
Fuse or MCB upstream
Proper AC-rated relay/contactors
Insulated enclosure
Correct wire gauge
Voltage sensor across Live-Neutral
Current sensor in series with Live
No mains wiring on breadboard
Low-voltage and high-voltage separation
RCD/GFCI where appropriate
Surge protection if needed
```

The product is useful, but it should be marketed as a **monitoring, protection, and smart load-control system**, not as a replacement for fuses, breakers, or surge protection.
