# Future Work

This MVP keeps the demo reliable and self-contained. These items should be completed before a production pilot.

## Real Notifications

- Replace mock SMS/call/email logs with a provider such as Twilio, Africa's Talking, SendGrid, or an ELPA internal notification gateway.
- Add verified recipient lists, escalation schedules, opt-out controls, delivery receipts, and retry rules.
- Keep the safety governor as the final authority before any automated control action.

## Production Data Sources

- Replace seeded weather, tariff, billing, maintenance, outage, and demand signals with ELPA-approved data feeds.
- Add source timestamps, quality flags, and fallback behavior for stale or unavailable APIs.
- Store external API payloads for auditability.

## Security And Deployment

- Move from SQLite to PostgreSQL for multi-user deployment.
- Add HTTPS, stricter CORS, refresh tokens, password policy, audit logs, and admin activity history.
- Add customer onboarding workflows for real hardware registration, system ownership transfer, and device credential rotation.

## Industrial Controls

- Integrate industrial protocols such as Modbus TCP/RTU or OPC UA when the hardware moves beyond the prototype gateway.
- Add three-phase voltage/current, frequency, power factor, harmonics, and calibrated metering support.
- Add protection coordination, lockout/tagout awareness, manual operator approval modes, and fail-safe behavior for communication loss.

## AI Improvements

- Connect OpenRouter using `OPENROUTER_API_KEY` after local verification.
- Add model evaluation datasets for normal, warning, critical, sensor-fault, and recovery scenarios.
- Add RAG documents for ELPA load-shedding policy, tariff rules, maintenance procedures, and customer SLA rules.
