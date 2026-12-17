# Visual Assets

- `dashboard-preview.png` — Captured desktop UI of the selected-system operations console (`SYS-MOCK-102` Factory Feeder A), showing live multi-series Recharts waveforms, Normal/Warning/Critical state strip, metric cards, safety governor, relay states, and safety limits editor.
- `fleet-map-preview.png` — Captured desktop UI of the map-first fleet overview across seeded Addis Ababa service areas.
- `circuit-diagram.png` — Complete hardware wiring diagram (`5000 × 3750 px`, vector SVG export from Cirkit Designer project [`docs/hardware/cirkit/smart_grid_hardware.ckt`](../hardware/cirkit/smart_grid_hardware.ckt)), matching `hardware_mega.ino` and `hardware_esp32.ino` (Arduino Mega 2560, ESP32 DevKit, 1N4148 + 10 kΩ UART level shifter, ZMPT101B, ACS712, LM35, 16×2 parallel HD44780 LCD, 2-channel active-LOW relay, RGB LED, and buzzer).
- `simulide-bench-schematic.png` — SimulIDE / potentiometer bench mode wiring diagram (`4600 × 2834 px`, exported from [`docs/hardware/cirkit/smart_grid_simulation.ckt`](../hardware/cirkit/smart_grid_simulation.ckt)), matching `mega_sim.ino` and `simulation/final.sim1`.
- `simulide-circuit.png` — Full SimulIDE simulation circuit screenshot (`simulation/final.sim1`, Figure 2 of `docs/technical-report.pdf`).
- `simulide-vs-cirkit-montage.png` — Side-by-side comparison of the SimulIDE reference circuit & superseded legacy diagram against the firmware-verified Cirkit Designer schematics.
- `cirkit-workflow-montage.mp4` — Highlight reel of importing and vector-exporting both Cirkit Designer schematics.

<!-- TODO: add physical hardware wiring / breadboard prototype photo (e.g. hardware-prototype.jpg) -->
