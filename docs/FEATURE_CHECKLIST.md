# Feature Checklist

Use this as the final review list for the ELPA Smart Grid AI Platform demo.

## Hardware And Simulation Loop

- [ ] SimulIDE Mega sends live voltage/current/temperature/humidity readings through the bridge.
- [ ] FastAPI receives live readings over `/ws/esp32`.
- [ ] Live readings are stored in the same database as historical seeded readings.
- [ ] Backend returns bridge-compatible actions: `NONE`, `SHED_P3`, `SHED_ALL`.
- [ ] Mega receives commands and changes relays, RGB LED, LCD, and buzzer.

## Safety And AI Decision Layer

- [ ] Deterministic safety governor makes the final relay decision.
- [ ] Warning state sheds Relay 1 / Priority 3 load only.
- [ ] Critical state sheds both Relay 1 and Relay 2.
- [ ] AI layer computes risk score, event type, summary, recommendation, and notification plan.
- [ ] AI uses recent readings, historical data, fluctuation, current ramp, temperature rise, and mocked external signals.
- [ ] OpenRouter can be connected later with `OPENROUTER_API_KEY` without breaking local fallback behavior.

## Admin Platform

- [ ] Admin login works with seeded account.
- [ ] Admin starts from a map-first interface with all accessible systems in the left pane.
- [ ] Admin can view all mocked and physical prototype systems.
- [ ] Admin can search systems by ID/name/area.
- [ ] Admin can create a customer account with account name, phone number, alert email, contact name, and password.
- [ ] Admin can attach multiple systems to a customer during account creation.
- [ ] Admin can choose each system location using a map picker.
- [ ] Admin can also enter each system latitude and longitude manually.
- [ ] Admin can view area-wide daily, weekly, and monthly telemetry.
- [ ] Admin can inspect a single system's readings, health, trends, AI insights, incidents, and notifications.
- [ ] Admin has a control settings page for editing every decision boundary used by the safety governor, including voltage, current, temperature, warning/shed, critical shed, recovery, and relay/load-priority limits.
- [ ] Admin control settings clearly explain how normal, warning, critical, and shed decisions are derived from the configured controls.
- [ ] Admin can create a new customer account.

## Company / Client Platform

- [ ] Company login works with seeded account.
- [ ] Company starts from a map-first interface showing only its own systems.
- [ ] Company only sees its own systems.
- [ ] Company can select each system from the left pane or from the map.
- [ ] Company dashboard data is system-bound after a system is selected.
- [ ] Company can view current readings and health.
- [ ] Company can check power availability for a selected system or service area.
- [ ] Company can view historic daily, weekly, and monthly reports/trends.
- [ ] Company can see component power consumption for the two relay-controlled loads.
- [ ] Company can export readings to CSV.
- [ ] Mock password reset flow returns a reset token and updates the password.

## Dashboard Visuals

- [ ] Telemetry graph shows voltage, current, and temperature, power.
- [ ] Selected-system dashboard places the telemetry graph first, directly below the page title.
- [ ] Graph includes colored normal/warning/critical state sections.
- [ ] Safety governor decision is visible on the dashboard.
- [ ] Relay ON/OFF state is visible for both appliances.
- [ ] AI risk percentage includes a short explanation.
- [ ] AI agent and mock notification section is displayed as readable cards.
- [ ] Daily/weekly/monthly selector changes metrics, graph, state counts, AI history, notifications, area summaries, and CSV export.
- [ ] Map is shown only on the system-selection page and is hidden after a system dashboard is opened.

## Data Model And Mock Data

- [ ] Seeded database includes admin user, company user, company, areas, systems, readings, load components, external signals, AI insights, incidents, and notifications.
- [ ] Mock systems include location coordinates for map display.
- [ ] Mock external data includes weather temperature, demand index, tariff level, outage risk, and summary.
- [ ] Prototype system displays only two appliances matching the two relays.

## Verification

- [ ] Backend unit tests pass.
- [ ] Frontend production build passes.
- [ ] API smoke test passes for login, systems, areas, system detail, and CSV export.
- [ ] WebSocket smoke test returns expected relay action for normal, warning, and critical readings.
- [ ] Live simulation changes appear on the dashboard within a few seconds.
