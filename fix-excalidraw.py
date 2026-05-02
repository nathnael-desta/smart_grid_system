#!/usr/bin/env python3
"""
Fix Excalidraw circuit diagram by adding all missing text elements.

The MCP server exported the file with `label` fields on rectangles/arrows,
but Excalidraw needs separate bound text elements with proper `containerId`
and the parent's `boundElements` array referencing them.

This script:
1. Reads the existing .excalidraw JSON
2. Adds boundElements entries to rectangles and arrows that need labels
3. Creates bound text elements for those rectangles and arrows
4. Creates free-standing text elements
5. Writes the fixed file back
"""

import json
import math
import random

INPUT_FILE = "/home/nate/code/final_year_project/circuit-diagram.excalidraw"
OUTPUT_FILE = INPUT_FILE  # overwrite in place


def make_seed():
    return random.randint(100000000, 2000000000)


def make_bound_text(
    parent_id,
    parent_x,
    parent_y,
    parent_width,
    parent_height,
    text,
    font_size,
    font_family=2,
    stroke_color="#1e1e1e",
):
    """Create a bound text element for a rectangle or arrow."""
    text_id = f"text-for-{parent_id}"
    num_lines = text.count("\n") + 1
    line_height = 1.25
    text_height = num_lines * font_size * line_height

    # For rectangles, center the text inside the parent
    # For arrows, position near the midpoint (handled by caller adjusting x/y)
    text_x = parent_x + 10
    text_y = parent_y + (parent_height - text_height) / 2
    text_width = parent_width - 20

    return {
        "id": text_id,
        "type": "text",
        "x": text_x,
        "y": text_y,
        "width": text_width,
        "height": text_height,
        "text": text,
        "fontSize": font_size,
        "fontFamily": font_family,
        "textAlign": "center",
        "verticalAlign": "middle",
        "containerId": parent_id,
        "originalText": text,
        "autoResize": True,
        "lineHeight": line_height,
        "strokeColor": stroke_color,
        "backgroundColor": "transparent",
        "fillStyle": "solid",
        "strokeWidth": 2,
        "strokeStyle": "solid",
        "roughness": 1,
        "opacity": 100,
        "angle": 0,
        "seed": make_seed(),
        "groupIds": [],
        "frameId": None,
        "roundness": None,
        "boundElements": [],
        "isDeleted": False,
        "link": None,
        "locked": False,
    }


def make_arrow_bound_text(
    arrow_id,
    arrow_x,
    arrow_y,
    arrow_points,
    text,
    font_size=16,
    font_family=3,
    stroke_color="#1e1e1e",
):
    """Create a bound text element for an arrow, positioned at its midpoint."""
    text_id = f"text-for-{arrow_id}"
    num_lines = text.count("\n") + 1
    line_height = 1.25
    text_height = num_lines * font_size * line_height
    # Estimate width based on text length
    text_width = max(len(line) for line in text.split("\n")) * font_size * 0.6

    # Calculate midpoint of the arrow
    if len(arrow_points) >= 2:
        p0 = arrow_points[0]
        p1 = arrow_points[-1]
        mid_x = arrow_x + (p0[0] + p1[0]) / 2
        mid_y = arrow_y + (p0[1] + p1[1]) / 2
    else:
        mid_x = arrow_x
        mid_y = arrow_y

    text_x = mid_x - text_width / 2
    text_y = mid_y - text_height / 2

    return {
        "id": text_id,
        "type": "text",
        "x": text_x,
        "y": text_y,
        "width": text_width,
        "height": text_height,
        "text": text,
        "fontSize": font_size,
        "fontFamily": font_family,
        "textAlign": "center",
        "verticalAlign": "middle",
        "containerId": arrow_id,
        "originalText": text,
        "autoResize": True,
        "lineHeight": line_height,
        "strokeColor": stroke_color,
        "backgroundColor": "transparent",
        "fillStyle": "solid",
        "strokeWidth": 2,
        "strokeStyle": "solid",
        "roughness": 1,
        "opacity": 100,
        "angle": 0,
        "seed": make_seed(),
        "groupIds": [],
        "frameId": None,
        "roundness": None,
        "boundElements": [],
        "isDeleted": False,
        "link": None,
        "locked": False,
    }


def make_free_text(
    text_id,
    x,
    y,
    text,
    font_size,
    font_family=2,
    stroke_color="#1e1e1e",
):
    """Create a free-standing text element (not bound to any container)."""
    num_lines = text.count("\n") + 1
    line_height = 1.25
    text_height = num_lines * font_size * line_height
    text_width = max(len(line) for line in text.split("\n")) * font_size * 0.6

    return {
        "id": text_id,
        "type": "text",
        "x": x,
        "y": y,
        "width": text_width,
        "height": text_height,
        "text": text,
        "fontSize": font_size,
        "fontFamily": font_family,
        "textAlign": "left",
        "verticalAlign": "top",
        "containerId": None,
        "originalText": text,
        "autoResize": True,
        "lineHeight": line_height,
        "strokeColor": stroke_color,
        "backgroundColor": "transparent",
        "fillStyle": "solid",
        "strokeWidth": 2,
        "strokeStyle": "solid",
        "roughness": 1,
        "opacity": 100,
        "angle": 0,
        "seed": make_seed(),
        "groupIds": [],
        "frameId": None,
        "roundness": None,
        "boundElements": [],
        "isDeleted": False,
        "link": None,
        "locked": False,
    }


def main():
    # Read the existing file
    with open(INPUT_FILE, "r") as f:
        data = json.load(f)

    elements = data["elements"]

    # Build a lookup of existing elements by ID
    elem_by_id = {}
    for elem in elements:
        elem_by_id[elem["id"]] = elem

    # ============================================================
    # RECTANGLE BOUND TEXT DEFINITIONS
    # ============================================================
    rect_labels = {
        "mega": {"text": "Arduino Mega 2560\n(5V Logic)", "fontSize": 22},
        "esp32": {"text": "ESP32 DevKit\n(3.3V Logic / WiFi)", "fontSize": 22},
        "zmpt": {"text": "ZMPT101B\nVoltage Sensor", "fontSize": 18},
        "acs712": {"text": "ACS712\nCurrent Sensor", "fontSize": 18},
        "dht11": {"text": "DHT11\nTemp & Humidity", "fontSize": 18},
        "ldr": {"text": "LDR (Photoresistor)\nLight Level Sensor", "fontSize": 18},
        "relay": {"text": "1-Channel Relay\nSignal → D8", "fontSize": 18},
        "rgb-led": {
            "text": "RGB LED (w/ resistors)\nR→D9  G→D10  B→D11",
            "fontSize": 16,
        },
        "buzzer": {"text": "Active Buzzer\nVCC → D12, GND", "fontSize": 18},
        "lcd": {"text": "LCD 1602 (I2C)\nSDA→20  SCL→21", "fontSize": 18},
        "diode": {
            "text": "1N4148 Diode\n(Level Shifter 5V→3.3V)",
            "fontSize": 16,
        },
        "pullup": {
            "text": "10kΩ Pull-up Resistor\nGPIO16 → 3.3V",
            "fontSize": 16,
        },
        "fastapi": {
            "text": "FastAPI Server\n(Intelligence Layer)",
            "fontSize": 18,
        },
        "pysad": {"text": "PySAD\nAnomaly Detection", "fontSize": 18},
        "llm": {"text": "LLM Agent\n(GPT-4o / Llama)", "fontSize": 18},
        "rag": {
            "text": "RAG Knowledge Base\n(Grid Codes / ASHRAE)",
            "fontSize": 16,
        },
        "dashboard": {
            "text": "React Dashboard\n(Live Visualization)",
            "fontSize": 18,
        },
        "battery": {
            "text": "9V Battery /\nPower Supply Module",
            "fontSize": 18,
        },
        "rail5v": {"text": "5V Rail\n(Sensors + Actuators)", "fontSize": 16},
        "rail3v": {"text": "3.3V Rail\n(ESP32 Only)", "fontSize": 16},
        "gnd-rail": {"text": "Common GND\n(All Boards)", "fontSize": 16},
    }

    # Zone rectangles that should NOT get bound text
    zone_ids = {"zone-mega", "zone-esp", "zone-backend", "zone-power", "demo-box"}

    # ============================================================
    # ARROW BOUND TEXT DEFINITIONS
    # ============================================================
    arrow_labels = {
        "arr-zmpt-mega": "A0",
        "arr-acs-mega": "A1",
        "arr-dht-mega": "D2",
        "arr-ldr-mega": "A2",
        "arr-mega-relay": "D8",
        "arr-mega-rgb": "D9-11",
        "arr-mega-buzzer": "D12",
        "arr-mega-lcd": "I2C",
        "arr-mega-diode": "TX1 (Pin 18)",
        "arr-diode-esp": "RX2 (GPIO16)",
        "arr-pullup-esp": "3.3V pull-up",
        "arr-esp-mega": "TX2 (GPIO17) → RX1 (Pin 19)",
        "arr-esp-fastapi": "WiFi / MQTT",
        "arr-fastapi-pysad": "stream data",
        "arr-pysad-llm": "anomaly?",
        "arr-llm-rag": "query policy",
        "arr-llm-fastapi": "Shed_Load cmd",
        "arr-fastapi-dash": "WebSocket",
        "arr-battery-5v": "5V",
        "arr-battery-3v": "3.3V",
        "arr-battery-gnd": "GND",
    }

    # ============================================================
    # FREE-STANDING TEXT DEFINITIONS
    # ============================================================
    free_texts = [
        {
            "id": "title",
            "x": 250,
            "y": 20,
            "fontSize": 30,
            "fontFamily": 2,
            "strokeColor": "#1e1e1e",
            "text": "Agentic Smart Power Outage & Grid Health Monitoring System\nComplete Circuit Diagram",
        },
        {
            "id": "zone-mega-label",
            "x": 50,
            "y": 115,
            "fontSize": 22,
            "fontFamily": 2,
            "strokeColor": "#1971c2",
            "text": "ARDUINO MEGA 2560 DOMAIN (5V)",
        },
        {
            "id": "zone-esp-label",
            "x": 800,
            "y": 115,
            "fontSize": 22,
            "fontFamily": 2,
            "strokeColor": "#9c36b5",
            "text": "ESP32 DOMAIN (3.3V Logic)",
        },
        {
            "id": "zone-backend-label",
            "x": 800,
            "y": 695,
            "fontSize": 22,
            "fontFamily": 2,
            "strokeColor": "#e8590c",
            "text": "CLOUD / BACKEND (Software Stack)",
        },
        {
            "id": "zone-power-label",
            "x": 50,
            "y": 1355,
            "fontSize": 22,
            "fontFamily": 2,
            "strokeColor": "#e03131",
            "text": "POWER SUPPLY RAIL",
        },
        {
            "id": "csv-note",
            "x": 520,
            "y": 180,
            "fontSize": 14,
            "fontFamily": 3,
            "strokeColor": "#868e96",
            "text": 'Sends CSV packet\n"V, I, T, H" every 100ms',
        },
        {
            "id": "sensors-label",
            "x": 60,
            "y": 310,
            "fontSize": 20,
            "fontFamily": 2,
            "strokeColor": "#2f9e44",
            "text": "SENSORS (Inputs to Mega)",
        },
        {
            "id": "zmpt-pin",
            "x": 330,
            "y": 370,
            "fontSize": 14,
            "fontFamily": 3,
            "strokeColor": "#2f9e44",
            "text": "VCC → 5V\nGND → GND\nOut → A0",
        },
        {
            "id": "acs712-pin",
            "x": 330,
            "y": 500,
            "fontSize": 14,
            "fontFamily": 3,
            "strokeColor": "#2f9e44",
            "text": "VCC → 5V\nGND → GND\nOut → A1",
        },
        {
            "id": "dht11-pin",
            "x": 330,
            "y": 630,
            "fontSize": 14,
            "fontFamily": 3,
            "strokeColor": "#2f9e44",
            "text": "VCC → 5V\nGND → GND\nData → D2",
        },
        {
            "id": "ldr-pin",
            "x": 330,
            "y": 760,
            "fontSize": 14,
            "fontFamily": 3,
            "strokeColor": "#2f9e44",
            "text": "Leg1 → 5V\nLeg2 → A2\n  + 10kΩ → GND",
        },
        {
            "id": "actuators-label",
            "x": 60,
            "y": 890,
            "fontSize": 20,
            "fontFamily": 2,
            "strokeColor": "#e8590c",
            "text": "ACTUATORS & DISPLAY (Outputs from Mega)",
        },
        {
            "id": "link-label",
            "x": 810,
            "y": 310,
            "fontSize": 20,
            "fontFamily": 2,
            "strokeColor": "#e03131",
            "text": "INTER-BOARD SERIAL LINK",
        },
        {
            "id": "tx-detail",
            "x": 1090,
            "y": 350,
            "fontSize": 14,
            "fontFamily": 3,
            "strokeColor": "#e03131",
            "text": "TX Path (Mega → ESP32):\n\nMega Pin 18 (TX1)\n  → Cathode of 1N4148\n  → Anode → ESP32 GPIO 16 (RX2)\n  + 10kΩ pull-up to 3.3V",
        },
        {
            "id": "rx-detail",
            "x": 1090,
            "y": 490,
            "fontSize": 14,
            "fontFamily": 3,
            "strokeColor": "#9c36b5",
            "text": "RX Path (ESP32 → Mega):\n\nESP32 GPIO 17 (TX2)\n  → Mega Pin 19 (RX1)\n  (Direct — 3.3V safe for 5V input)",
        },
        {
            "id": "gnd-note",
            "x": 1090,
            "y": 590,
            "fontSize": 14,
            "fontFamily": 3,
            "strokeColor": "#e03131",
            "text": "Common GND:\nMega GND ↔ ESP32 GND\n(Required for signal reference)",
        },
        {
            "id": "legend-title",
            "x": 60,
            "y": 1530,
            "fontSize": 22,
            "fontFamily": 2,
            "strokeColor": "#1e1e1e",
            "text": "LEGEND",
        },
        {
            "id": "legend-green",
            "x": 60,
            "y": 1570,
            "fontSize": 16,
            "fontFamily": 2,
            "strokeColor": "#2f9e44",
            "text": "━━  Green solid: Sensor data path (analog/digital inputs)",
        },
        {
            "id": "legend-orange",
            "x": 60,
            "y": 1600,
            "fontSize": 16,
            "fontFamily": 2,
            "strokeColor": "#e8590c",
            "text": "━━  Orange solid: Actuator control path (digital outputs)",
        },
        {
            "id": "legend-red",
            "x": 60,
            "y": 1630,
            "fontSize": 16,
            "fontFamily": 2,
            "strokeColor": "#e03131",
            "text": "- -  Red dashed: Serial TX path (level-shifted via 1N4148 diode)",
        },
        {
            "id": "legend-purple",
            "x": 60,
            "y": 1660,
            "fontSize": 16,
            "fontFamily": 2,
            "strokeColor": "#9c36b5",
            "text": "- -  Purple dashed: Serial RX path (direct 3.3V → 5V, safe)",
        },
        {
            "id": "legend-gray",
            "x": 60,
            "y": 1690,
            "fontSize": 16,
            "fontFamily": 2,
            "strokeColor": "#868e96",
            "text": "···  Gray dotted: Pull-up resistor connection",
        },
        {
            "id": "legend-blue",
            "x": 60,
            "y": 1720,
            "fontSize": 16,
            "fontFamily": 2,
            "strokeColor": "#1971c2",
            "text": "━━  Blue solid: WebSocket / visualization data",
        },
        {
            "id": "legend-cyan",
            "x": 60,
            "y": 1750,
            "fontSize": 16,
            "fontFamily": 2,
            "strokeColor": "#0c8599",
            "text": "━━  Cyan solid: AI pipeline (stream → anomaly → LLM → RAG)",
        },
        {
            "id": "demo-label",
            "x": 710,
            "y": 1545,
            "fontSize": 22,
            "fontFamily": 2,
            "strokeColor": "#e03131",
            "text": "DEMO SCENARIO (Agent Logic)",
        },
        {
            "id": "demo-text",
            "x": 710,
            "y": 1590,
            "fontSize": 15,
            "fontFamily": 3,
            "strokeColor": "#1e1e1e",
            "text": '1. INPUT:  ACS712 detects high current + DHT11 detects high temp\n2. MEGA:   Sends CSV packet "230.5, 4.8, 42, 85" via Serial\n3. ESP32:  Forwards to FastAPI via WiFi / MQTT\n4. PySAD:  Flags anomaly → LLM reasons: "Transformer stress"\n5. RAG:    LLM queries ASHRAE load-shedding policy\n6. ACTION: Shed_Load command → ESP32 → Mega\n7. MEGA:   Trips Relay (D8), flashes RGB LED Red, Buzzer 2s',
        },
    ]

    # ============================================================
    # STEP 1: Process rectangle bound text
    # ============================================================
    new_text_elements = []

    for rect_id, label_info in rect_labels.items():
        if rect_id not in elem_by_id:
            print(f"WARNING: Rectangle '{rect_id}' not found in file, skipping")
            continue

        rect = elem_by_id[rect_id]
        text_id = f"text-for-{rect_id}"

        # Add boundElements to the rectangle
        rect["boundElements"] = [{"id": text_id, "type": "text"}]

        # Remove the non-standard 'label' field if present
        if "label" in rect:
            del rect["label"]

        # Create the bound text element
        text_elem = make_bound_text(
            parent_id=rect_id,
            parent_x=rect["x"],
            parent_y=rect["y"],
            parent_width=rect["width"],
            parent_height=rect["height"],
            text=label_info["text"],
            font_size=label_info["fontSize"],
            font_family=rect.get("fontFamily", 2),
            stroke_color="#1e1e1e",
        )
        new_text_elements.append(text_elem)

    # ============================================================
    # STEP 2: Process arrow bound text
    # ============================================================
    for arrow_id, label_text in arrow_labels.items():
        if arrow_id not in elem_by_id:
            print(f"WARNING: Arrow '{arrow_id}' not found in file, skipping")
            continue

        arrow = elem_by_id[arrow_id]
        text_id = f"text-for-{arrow_id}"

        # Add boundElements to the arrow
        arrow["boundElements"] = [{"id": text_id, "type": "text"}]

        # Remove the non-standard 'label' field if present
        if "label" in arrow:
            del arrow["label"]

        # Create the bound text element
        text_elem = make_arrow_bound_text(
            arrow_id=arrow_id,
            arrow_x=arrow["x"],
            arrow_y=arrow["y"],
            arrow_points=arrow.get("points", [[0, 0]]),
            text=label_text,
            font_size=16,
            font_family=3,
            stroke_color=arrow.get("strokeColor", "#1e1e1e"),
        )
        new_text_elements.append(text_elem)

    # ============================================================
    # STEP 3: Clean up zone rectangles (remove label if present)
    # ============================================================
    for zone_id in zone_ids:
        if zone_id in elem_by_id and "label" in elem_by_id[zone_id]:
            del elem_by_id[zone_id]["label"]

    # ============================================================
    # STEP 4: Create free-standing text elements
    # ============================================================
    free_text_elements = []
    for ft in free_texts:
        text_elem = make_free_text(
            text_id=ft["id"],
            x=ft["x"],
            y=ft["y"],
            text=ft["text"],
            font_size=ft["fontSize"],
            font_family=ft.get("fontFamily", 2),
            stroke_color=ft.get("strokeColor", "#1e1e1e"),
        )
        free_text_elements.append(text_elem)

    # ============================================================
    # STEP 5: Also remove 'fontSize' and 'fontFamily' from
    # rectangle/arrow elements (non-standard at top level)
    # ============================================================
    for elem in elements:
        if elem["type"] in ("rectangle", "arrow"):
            elem.pop("fontSize", None)
            elem.pop("fontFamily", None)

    # ============================================================
    # STEP 6: Append all new text elements
    # ============================================================
    elements.extend(new_text_elements)
    elements.extend(free_text_elements)

    # ============================================================
    # STEP 7: Write the result
    # ============================================================
    with open(OUTPUT_FILE, "w") as f:
        json.dump(data, f, indent=2, ensure_ascii=False)

    # Print summary
    print(f"Done! Wrote {OUTPUT_FILE}")
    print(f"  Original elements: {len(elements) - len(new_text_elements) - len(free_text_elements)}")
    print(f"  Bound text elements added: {len(new_text_elements)}")
    print(f"  Free-standing text elements added: {len(free_text_elements)}")
    print(f"  Total elements: {len(elements)}")


if __name__ == "__main__":
    main()
