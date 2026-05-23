# ELPA Smart Grid AI Platform Use Cases

## Product Description

The product is an **AI-assisted smart grid monitoring and load-control platform** for ELPA-managed deployments.

Each physical unit monitors a local electrical system and sends live telemetry to the platform:

```text
Voltage
Current
Temperature
Humidity
Relay/load state
System health
```

The platform stores live and historical readings, shows systems on a map, provides customer-specific dashboards, detects abnormal grid behavior, and produces AI-assisted explanations and recommendations. Relay decisions are enforced by a deterministic safety governor, while the AI layer performs risk scoring, event interpretation, forecasting, and notification planning.

Current demo hardware/simulation uses two relay-controlled loads:

```text
Relay 1: Priority 3 load, shed first
Relay 2: Priority 2 load, shed during critical events
```

---

## Primary Users

### ELPA Admin

The admin manages all customer accounts and all deployed systems.

Admin can:

```text
Log in
Create customer accounts
Attach one or more systems to a customer
Place each system on a map
Search systems by ID/name/area
Select a system from the map or side pane
View live and historical telemetry
View area-wide health trends
View AI insights and mock alerts
```

### Customer / Company Account

The customer monitors only systems assigned to their account.

Customer can:

```text
Log in
Reset password through the mock flow
See their own systems in the left pane and on the map
Select a system from the map or side pane
View system health, readings, trends, relay state, and AI insights
Export readings to CSV
```

---

## Use Case 1: Admin Creates A Customer With Multiple Systems

### Goal

Allow ELPA to onboard a customer and register all monitoring units installed for that customer.

### Flow

```text
1. Admin logs in.
2. Admin opens "New customer".
3. Admin enters:
   - Account name
   - Contact name
   - Phone number
   - Alert email
4. Admin adds one or more systems.
5. For each system, admin enters:
   - System ID
   - System name
   - Latitude
   - Longitude
   - Optional area
6. Admin can also click the mini map picker to set coordinates.
7. Platform creates the customer account and links systems to that customer.
```

### Value

ELPA can model real deployments where one customer may have several physical monitoring units across branches, buildings, factories, or substations.

---

## Use Case 2: Map-Based System Selection

### Goal

Make the map the main way to locate and open monitored systems.

### Admin Behavior

```text
Admin starts on a map-first interface.
Left pane lists all accessible systems.
Right side shows a large map with all deployments.
Admin clicks a marker or a side-pane system.
The selected system dashboard opens below the map.
```

### Customer Behavior

```text
Customer starts on the same map-first interface.
Left pane lists only that customer's systems.
Map shows only that customer's systems.
Customer clicks a marker or side-pane system.
The selected system dashboard opens below the map.
```

### Value

This mirrors dispatch and ride-style location selection: operators use geography first, then inspect the selected asset.

---

## Use Case 3: Live Hardware Or Simulation Monitoring

### Goal

Prove that the physical/simulated unit sends live readings and that the platform updates in near real time.

### Flow

```text
1. SimulIDE or real hardware reads voltage/current/temperature/humidity.
2. Mega sends CSV readings.
3. Bridge or ESP32 forwards readings to FastAPI over WebSocket.
4. Backend stores readings in SQLite.
5. Dashboard refreshes selected-system telemetry.
6. Graphs and health values change as sensor values change.
```

### Demo Behavior

When pots are changed in simulation:

```text
Voltage line moves
Current line moves
Temperature line moves
Health score changes
AI risk changes
Relay decision changes
Normal/warning/critical graph stages update
```

---

## Use Case 4: Safety-Governed Load Shedding

### Goal

Protect equipment and reduce electrical stress using deterministic relay actions.

### Decision States

```text
NORMAL:
    Relay 1 ON
    Relay 2 ON

WARNING / SHED_P3:
    Relay 1 OFF
    Relay 2 ON

CRITICAL / SHED_ALL:
    Relay 1 OFF
    Relay 2 OFF
```

### Trigger Examples

```text
Under-voltage
Over-voltage
Over-current
High temperature
High current + high temperature transformer stress
```

### Important Safety Positioning

The AI layer does not directly trip relays. The deterministic safety governor produces the final relay command. AI explains, forecasts, scores risk, recommends action, and plans alerts.

---

## Use Case 5: AI-Assisted Grid Health Interpretation

### Goal

Make the system smarter than simple threshold alarms by using history, equipment context, and mocked external data.

### Inputs Used By The AI Layer

```text
Latest readings
Historical readings
Voltage fluctuation
Current ramp rate
Temperature rise rate
Predicted current
System location
Mocked area demand
Mocked weather
Mocked tariff level
Mocked outage risk
```

### AI Outputs

```text
Risk percentage
Plain-language risk label
Event type
Short summary
Recommendation
Mock notification plan
Optional OpenRouter-generated summary
```

### Example

```text
Input:
    Current is rising
    Temperature is above threshold
    Area demand is high

Output:
    Event: critical transformer stress
    Risk: critical
    Recommendation: keep non-essential loads disconnected until stable
```

---

## Use Case 6: Customer System Dashboard

### Goal

Show all operational information for the selected system.

### Dashboard Sections

```text
Range metrics: daily / weekly / monthly
Telemetry graph: voltage, current, temperature
Colored state strip: normal, warning, critical
Safety governor decision
Power availability checking
Relay state tiles
Load/component power consumption
AI insight card
Mock notification card
CSV export
```

### Value

Customers can understand system health without reading backend logs or raw sensor values.

---

## Use Case 7: Daily, Weekly, And Monthly Reports

### Goal

Let admin and customers inspect different time ranges.

### Range Selector Changes

```text
Summary metrics
Telemetry graph
Normal/warning/critical counts
AI insight history
Notification history
Incident history
Area averages
CSV export
```

### Value

Daily view helps with live diagnosis. Weekly and monthly views help with trends, repeated faults, and planning.

---

## Use Case 8: Area-Wide Admin Monitoring

### Goal

Give ELPA a regional view of deployed systems.

### Admin Can See

```text
Area name
Number of systems
Average voltage
Average current
Average health
Map distribution
```

### Value

This helps identify whether a problem is local to one customer/system or shared across an area.

---

## Use Case 9: Mock Alerts And Future Real Notifications

### Goal

Show how the platform would notify people when AI/safety logic detects important events.

### Current Demo

The platform logs mock notifications:

```text
In-app alert
Mock SMS
Mock call
```

The customer's email is stored because it will be used for real alerts later.

### Future Production Behavior

```text
Email alerts
SMS alerts
Voice call escalation
Operator acknowledgement
Delivery status
Escalation policy
```

---

## Use Case 10: CSV Export For Customer Reporting

### Goal

Allow customers to export system readings.

### Export Includes

```text
Timestamp
Voltage
Current
Temperature
Humidity
Action
Anomaly flag
Reason
Health score
Source
```

### Value

Customers can share reports with maintenance teams, managers, or ELPA support.

---

## Use Case 11: Simulation-Based Evaluation

### Goal

Demonstrate the product without needing many physical units.

### What Is Real In The Demo

```text
Live telemetry path
Backend storage
Safety decisions
Relay commands
Dashboard updates
AI insight generation
Customer/admin role separation
```

### What Is Mocked

```text
Additional deployed systems
Historical data
Weather/demand/tariff/outage inputs
SMS/call/email delivery
Future OpenRouter connection
```

### Value

Evaluators can see the complete product behavior even though only one physical/simulated hardware unit exists.

---

## Final Product Statement

> ELPA Smart Grid AI Platform is a map-based monitoring and load-control system that lets ELPA manage customer deployments, monitor live and historical electrical health, detect voltage/current/temperature anomalies, explain risk with an AI-assisted agent, and enforce safe staged relay actions through a deterministic safety governor.

---

## What The Product Is Not

The system is not a replacement for:

```text
Fuses
Breakers
RCD/GFCI protection
Surge protection
Certified industrial protection relays
Proper electrical enclosure and wiring practices
```

The correct positioning is:

```text
Primary safety devices protect wiring and people.
This platform monitors system health, manages prioritized loads, stores telemetry, and helps operators understand and respond to electrical stress.
```
