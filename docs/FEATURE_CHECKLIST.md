# Feature Checklist

Use this as the final review list for the smart grid demo.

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
- [ ] AI uses recent readings, historical data, fluctuation, current ramp, temperature rise, and external signals.
- [x] OpenRouter-backed AI responses are used when `OPENROUTER_API_KEY` is configured, with rule-based safety data supplied as context instead of pretending local heuristics are AI.
- [x] Floating AI chatbot can analyze seeded mock data, rolling live prototype readings, safety limits, incidents, notifications, and external signals.
- [x] AI chatbot accepts a provided date range and summarizes system behavior for that window in natural language.
- [x] AI chatbot keeps separate chat history for each selected system and a separate fleet-level thread.

## Admin Platform

- [ ] Admin login works with seeded account.
- [ ] Admin starts from a map-first interface with all accessible systems in the left pane.
- [ ] Admin can view all seeded and physical prototype systems.
- [ ] Admin can search systems by ID/name/area.
- [ ] Admin can create a customer account with account name, phone number, alert email, contact name, and password.
- [ ] Admin customer creation is available from the sidebar, not from the map canvas.
- [ ] Admin can attach multiple systems to a customer during account creation.
- [ ] Admin can choose each system location using a map picker.
- [ ] Admin can also enter each system latitude and longitude manually.
- [ ] Admin can view area-wide daily, weekly, and monthly telemetry.
- [ ] Admin can inspect a single system's readings, health, trends, AI insights, incidents, and notifications.
- [ ] Admin can edit each selected system's safety-governor decision boundaries from that system dashboard, including voltage, current, temperature, warning/shed, critical shed, recovery, and relay/load-priority limits.
- [ ] Admin control settings are scoped to the selected system and are not treated as one global admin setting for every project.
- [ ] Admin control settings clearly explain how normal, warning, critical, and shed decisions are derived from the configured controls.
- [ ] Settings are accessed from the sidebar user card and include account/profile context only.
- [ ] Admin can create a new customer account.

## Client Platform

- [ ] Client login works with seeded account.
- [ ] Client starts from a map-first interface showing only its own systems.
- [ ] Client only sees its own systems.
- [ ] Client UI does not show customer creation controls or safety range settings.
- [ ] Client can select each system from the left pane or from the map.
- [ ] Client dashboard data is system-bound after a system is selected.
- [ ] Client can view current readings and health.
- [ ] Client-visible project cards use the physical prototype's latest reading while preserving each selected system's historical use-case trend.
- [ ] Client can check power availability for a selected system or service area.
- [ ] Client can view historic daily, weekly, and monthly reports/trends.
- [ ] Client can see component power consumption for the two relay-controlled loads.
- [ ] Client can export readings to CSV.
- [ ] Password reset flow returns a reset token and updates the password.

## Dashboard Visuals

- [x] Telemetry graph shows voltage, current, temperature, and calculated power from whole-system voltage x current.
- [ ] Selected-system dashboard places the telemetry graph first, directly below the page title.
- [ ] Graph includes clear normal/warning/critical state sections.
- [ ] Frontend screens remain unbranded, use Manrope everywhere, remove rounded corners, include sharp hover/magnetic interaction states, and keep decorative UI neutral while preserving functional colors for graphs, map boundaries, status states, relay state, and risk severity.
- [ ] Safety governor decision is visible on the dashboard.
- [ ] Selected-system dashboard shows the current physical prototype reading for each project while keeping the trend graph tied to that project's historical scenario data.
- [ ] Selected-system dashboard shows selected-range voltage fluctuation explicitly as its own metric card in addition to using recent fluctuation in health and risk scoring.
- [ ] Relay ON/OFF state is visible for both appliances.
- [ ] AI risk percentage includes a short explanation.
- [ ] AI recommendations and notification section is displayed as readable cards.
- [x] Floating Intercom-style AI chat launcher is available from the dashboard.
- [ ] Last ten minutes/daily/weekly/monthly/year-to-date selector changes metrics, graph, state counts, AI history, notifications, area summaries, and CSV export.
- [ ] Last ten minutes/daily/weekly/monthly/year-to-date selector is hidden on the main map screen and shown only after a system is selected.
- [ ] Map is shown only on the system-selection page and is hidden after a system dashboard is opened.
- [ ] Main map fills the available content area on the system-selection screen.

## Data Model And Seed Data

- [ ] Seeded database includes admin user, client user, client account, areas, systems, readings, load components, external signals, AI insights, incidents, and notifications.
- [ ] Seed systems include location coordinates for map display.
- [ ] Seeded mock systems include distinct presentation history profiles such as historically bad, okay with peak stress, healthy baseline, and heat-sensitive industrial load.
- [ ] Seeded mock histories exaggerate voltage fluctuation, current ramps, heat events, and relay state changes enough for presentation features to be visually obvious.
- [ ] Mock systems project the physical prototype's latest live reading without overwriting their historical rolling scenario data.
- [ ] Seed external data includes weather temperature, demand index, tariff level, outage risk, and summary.
- [ ] Prototype system displays only two appliances matching the two relays.

## Verification

- [ ] Backend unit tests pass.
- [ ] Frontend production build passes.
- [ ] API smoke test passes for login, systems, areas, system detail, and CSV export.
- [ ] WebSocket smoke test returns expected relay action for normal, warning, and critical readings.
- [ ] Live simulation changes appear on the dashboard within a few seconds.
