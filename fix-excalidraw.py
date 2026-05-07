#!/usr/bin/env python3
"""Regenerate circuit-diagram.excalidraw with a clean, spacious layout."""
import json, random

def seed():
    return random.randint(1, 2**31)

def base(id, typ, x, y, **kw):
    el = {
        "id": id, "type": typ, "x": x, "y": y,
        "width": kw.get("width", 100), "height": kw.get("height", 50),
        "strokeColor": kw.get("strokeColor", "#1e1e1e"),
        "backgroundColor": kw.get("backgroundColor", "transparent"),
        "fillStyle": "solid",
        "strokeWidth": kw.get("strokeWidth", 2),
        "strokeStyle": kw.get("strokeStyle", "solid"),
        "roughness": kw.get("roughness", 1),
        "opacity": kw.get("opacity", 100),
        "angle": 0, "seed": seed(),
        "groupIds": [], "frameId": None, "roundness": None,
        "boundElements": kw.get("boundElements", []),
        "isDeleted": False, "link": None, "locked": False,
    }
    return el

def rect(id, x, y, w, h, bg, stroke, bound_text_id=None, **kw):
    el = base(id, "rectangle", x, y, width=w, height=h,
              backgroundColor=bg, strokeColor=stroke, **kw)
    if bound_text_id:
        el["boundElements"] = [{"id": bound_text_id, "type": "text"}]
    return el

def text_free(id, x, y, txt, fontSize=16, fontFamily=2, color="#1e1e1e"):
    lines = txt.split("\n")
    w = max(len(l) for l in lines) * fontSize * 0.62
    h = len(lines) * fontSize * 1.25
    el = base(id, "text", x, y, width=w, height=h, strokeColor=color)
    el.update({"text": txt, "originalText": txt, "fontSize": fontSize,
               "fontFamily": fontFamily, "textAlign": "left",
               "verticalAlign": "top", "containerId": None,
               "autoResize": True, "lineHeight": 1.25})
    return el

def text_bound(parent_id, x, y, w, h, txt, fontSize=18, fontFamily=2, color="#1e1e1e"):
    tid = f"text-for-{parent_id}"
    el = base(tid, "text", x, y, width=w, height=h, strokeColor=color)
    el.update({"text": txt, "originalText": txt, "fontSize": fontSize,
               "fontFamily": fontFamily, "textAlign": "center",
               "verticalAlign": "middle", "containerId": parent_id,
               "autoResize": True, "lineHeight": 1.25})
    return el

def arrow(id, x, y, points, color="#1e1e1e", sw=2, style="solid",
          start_id=None, end_id=None, bound_text_id=None):
    el = base(id, "arrow", x, y, strokeColor=color, strokeWidth=sw, strokeStyle=style)
    el["points"] = points
    el["startArrowhead"] = None
    el["endArrowhead"] = "arrow"
    el["roundness"] = {"type": 2}
    if start_id:
        el["startBinding"] = {"elementId": start_id, "focus": 0, "gap": 5, "fixedPoint": None}
    if end_id:
        el["endBinding"] = {"elementId": end_id, "focus": 0, "gap": 5, "fixedPoint": None}
    if bound_text_id:
        el["boundElements"] = [{"id": bound_text_id, "type": "text"}]
    return el

elements = []

# ========== TITLE ==========
elements.append(text_free("title", 280, 20,
    "Agentic Smart Power Outage & Grid Health Monitoring System\nComplete Circuit Diagram",
    fontSize=30, fontFamily=2))

# ========== ZONE BACKGROUNDS ==========
elements.append(rect("zone-mega", 30, 100, 750, 1380, "#a5d8ff", "#1971c2", opacity=20, strokeWidth=2))
elements.append(text_free("zone-mega-label", 50, 115,
    "ARDUINO MEGA 2560 DOMAIN (5V)", fontSize=22, fontFamily=2, color="#1971c2"))

elements.append(rect("zone-esp", 900, 100, 700, 620, "#eebefa", "#9c36b5", opacity=20, strokeWidth=2))
elements.append(text_free("zone-esp-label", 920, 115,
    "ESP32 DOMAIN (3.3V Logic)", fontSize=22, fontFamily=2, color="#9c36b5"))

elements.append(rect("zone-backend", 900, 800, 700, 560, "#ffd8a8", "#e8590c", opacity=20, strokeWidth=2))
elements.append(text_free("zone-backend-label", 920, 815,
    "CLOUD / BACKEND (Software Stack)", fontSize=22, fontFamily=2, color="#e8590c"))

elements.append(rect("zone-power", 30, 1550, 1570, 150, "#ffc9c9", "#e03131", opacity=20, strokeWidth=2))
elements.append(text_free("zone-power-label", 50, 1565,
    "POWER SUPPLY RAIL", fontSize=22, fontFamily=2, color="#e03131"))

# ========== MAIN BOARDS ==========
elements.append(rect("mega", 220, 180, 340, 120, "#a5d8ff", "#1971c2",
                      bound_text_id="text-for-mega", strokeWidth=3))
elements.append(text_bound("mega", 230, 195, 320, 90,
    "Arduino Mega 2560\n(5V Logic)", fontSize=24, color="#1971c2"))

elements.append(text_free("csv-note", 580, 200,
    "Sends CSV packet\n\"V, I, T, H\" every 100ms", fontSize=14, fontFamily=3, color="#868e96"))

elements.append(rect("esp32", 1050, 180, 340, 120, "#eebefa", "#9c36b5",
                      bound_text_id="text-for-esp32", strokeWidth=3))
elements.append(text_bound("esp32", 1060, 195, 320, 90,
    "ESP32 DevKit\n(3.3V Logic / WiFi)", fontSize=24, color="#9c36b5"))

# ========== SENSORS ==========
elements.append(text_free("sensors-label", 60, 350,
    "SENSORS (Inputs to Mega)", fontSize=22, fontFamily=2, color="#2f9e44"))

# ZMPT y=400
elements.append(rect("zmpt", 70, 400, 280, 100, "#b2f2bb", "#2f9e44",
                      bound_text_id="text-for-zmpt"))
elements.append(text_bound("zmpt", 80, 415, 260, 70,
    "ZMPT101B\nVoltage Sensor", fontSize=20, color="#2f9e44"))
elements.append(text_free("zmpt-pin", 380, 415,
    "VCC → 5V\nGND → GND\nOut → A0", fontSize=15, fontFamily=3, color="#2f9e44"))

# ACS712 y=550
elements.append(rect("acs712", 70, 550, 280, 100, "#b2f2bb", "#2f9e44",
                      bound_text_id="text-for-acs712"))
elements.append(text_bound("acs712", 80, 565, 260, 70,
    "ACS712\nCurrent Sensor", fontSize=20, color="#2f9e44"))
elements.append(text_free("acs712-pin", 380, 565,
    "VCC → 5V\nGND → GND\nOut → A1", fontSize=15, fontFamily=3, color="#2f9e44"))

# DHT11 y=700
elements.append(rect("dht11", 70, 700, 280, 100, "#b2f2bb", "#2f9e44",
                      bound_text_id="text-for-dht11"))
elements.append(text_bound("dht11", 80, 715, 260, 70,
    "DHT11\nTemp & Humidity", fontSize=20, color="#2f9e44"))
elements.append(text_free("dht11-pin", 380, 715,
    "VCC → 5V\nGND → GND\nData → D2", fontSize=15, fontFamily=3, color="#2f9e44"))

# LDR y=850
elements.append(rect("ldr", 70, 850, 280, 100, "#b2f2bb", "#2f9e44",
                      bound_text_id="text-for-ldr"))
elements.append(text_bound("ldr", 80, 865, 260, 70,
    "LDR (Photoresistor)\nLight Level Sensor", fontSize=20, color="#2f9e44"))
elements.append(text_free("ldr-pin", 380, 865,
    "Leg1 → 5V\nLeg2 → A2\n  + 10kΩ → GND", fontSize=15, fontFamily=3, color="#2f9e44"))

# ========== ACTUATORS ==========
elements.append(text_free("actuators-label", 60, 1010,
    "ACTUATORS & DISPLAY (Outputs from Mega)", fontSize=22, fontFamily=2, color="#e8590c"))

elements.append(rect("relay", 70, 1060, 280, 100, "#ffd8a8", "#e8590c",
                      bound_text_id="text-for-relay"))
elements.append(text_bound("relay", 80, 1075, 260, 70,
    "2-Channel Relay\nCh1→D7, Ch2→D8", fontSize=20, color="#e8590c"))

elements.append(rect("rgb-led", 430, 1060, 300, 100, "#ffd8a8", "#e8590c",
                      bound_text_id="text-for-rgb-led"))
elements.append(text_bound("rgb-led", 440, 1075, 280, 70,
    "RGB LED (w/ resistors)\nR→D9  G→D10  B→D11", fontSize=18, color="#e8590c"))

elements.append(rect("buzzer", 70, 1210, 280, 100, "#ffd8a8", "#e8590c",
                      bound_text_id="text-for-buzzer"))
elements.append(text_bound("buzzer", 80, 1225, 260, 70,
    "Active Buzzer\nVCC → D12, GND", fontSize=20, color="#e8590c"))

elements.append(rect("lcd", 430, 1210, 300, 100, "#ffd8a8", "#e8590c",
                      bound_text_id="text-for-lcd"))
elements.append(text_bound("lcd", 440, 1225, 280, 70,
    "LCD 1602 (I2C)\nSDA→20  SCL→21", fontSize=20, color="#e8590c"))

# ========== INTER-BOARD LINK ==========
elements.append(text_free("link-label", 940, 340,
    "INTER-BOARD SERIAL LINK", fontSize=22, fontFamily=2, color="#e03131"))

elements.append(rect("diode", 950, 400, 280, 100, "#e9ecef", "#868e96",
                      bound_text_id="text-for-diode"))
elements.append(text_bound("diode", 960, 415, 260, 70,
    "1N4148 Diode\n(Level Shifter 5V→3.3V)", fontSize=18, color="#495057"))

elements.append(rect("pullup", 950, 550, 280, 90, "#e9ecef", "#868e96",
                      bound_text_id="text-for-pullup"))
elements.append(text_bound("pullup", 960, 565, 260, 60,
    "10kΩ Pull-up Resistor\nGPIO16 → 3.3V", fontSize=18, color="#495057"))

elements.append(text_free("tx-detail", 1270, 390,
    "TX Path (Mega → ESP32):\n\nMega Pin 18 (TX1)\n  → Cathode of 1N4148\n  → Anode → ESP32 GPIO 16 (RX2)\n  + 10kΩ pull-up to 3.3V",
    fontSize=15, fontFamily=3, color="#e03131"))

elements.append(text_free("rx-detail", 1270, 540,
    "RX Path (ESP32 → Mega):\n\nESP32 GPIO 17 (TX2)\n  → Mega Pin 19 (RX1)\n  (Direct — 3.3V safe for 5V input)",
    fontSize=15, fontFamily=3, color="#9c36b5"))

elements.append(text_free("gnd-note", 1270, 670,
    "Common GND:\nMega GND ↔ ESP32 GND\n(Required for signal reference)",
    fontSize=15, fontFamily=3, color="#e03131"))

# ========== BACKEND ==========
elements.append(rect("fastapi", 940, 870, 280, 100, "#b2f2bb", "#2f9e44",
                      bound_text_id="text-for-fastapi"))
elements.append(text_bound("fastapi", 950, 885, 260, 70,
    "FastAPI Server\n(Intelligence Layer)", fontSize=20, color="#2f9e44"))

elements.append(rect("pysad", 1280, 870, 280, 100, "#99e9f2", "#0c8599",
                      bound_text_id="text-for-pysad"))
elements.append(text_bound("pysad", 1290, 885, 260, 70,
    "PySAD\nAnomaly Detection", fontSize=20, color="#0c8599"))

elements.append(rect("llm", 940, 1030, 280, 100, "#eebefa", "#9c36b5",
                      bound_text_id="text-for-llm"))
elements.append(text_bound("llm", 950, 1045, 260, 70,
    "LLM Agent\n(GPT-4o / Llama)", fontSize=20, color="#9c36b5"))

elements.append(rect("rag", 1280, 1030, 280, 100, "#99e9f2", "#0c8599",
                      bound_text_id="text-for-rag"))
elements.append(text_bound("rag", 1290, 1045, 260, 70,
    "RAG Knowledge Base\n(Grid Codes / ASHRAE)", fontSize=18, color="#0c8599"))

elements.append(rect("dashboard", 1020, 1200, 300, 100, "#a5d8ff", "#1971c2",
                      bound_text_id="text-for-dashboard"))
elements.append(text_bound("dashboard", 1030, 1215, 280, 70,
    "React Dashboard\n(Live Visualization)", fontSize=20, color="#1971c2"))

# ========== POWER RAIL ==========
elements.append(rect("battery", 60, 1590, 280, 80, "#ffc9c9", "#e03131",
                      bound_text_id="text-for-battery"))
elements.append(text_bound("battery", 70, 1605, 260, 50,
    "9V Battery /\nPower Supply Module", fontSize=20, color="#e03131"))

elements.append(rect("rail5v", 430, 1590, 260, 80, "#ffc9c9", "#e03131",
                      bound_text_id="text-for-rail5v"))
elements.append(text_bound("rail5v", 440, 1605, 240, 50,
    "5V Rail\n(Sensors + Actuators)", fontSize=18, color="#e03131"))

elements.append(rect("rail3v", 780, 1590, 260, 80, "#ffc9c9", "#e03131",
                      bound_text_id="text-for-rail3v"))
elements.append(text_bound("rail3v", 790, 1605, 240, 50,
    "3.3V Rail\n(ESP32 Only)", fontSize=18, color="#e03131"))

elements.append(rect("gnd-rail", 1130, 1590, 260, 80, "#ffc9c9", "#e03131",
                      bound_text_id="text-for-gnd-rail"))
elements.append(text_bound("gnd-rail", 1140, 1605, 240, 50,
    "Common GND\n(All Boards)", fontSize=18, color="#e03131"))

# ========== ARROWS ==========
# Sensor → Mega (going upward)
for aid, sid, lbl, fx, fy in [
    ("arr-zmpt-mega", "zmpt", "A0", 250, 400),
    ("arr-acs-mega", "acs712", "A1", 280, 550),
    ("arr-dht-mega", "dht11", "D2", 310, 700),
    ("arr-ldr-mega", "ldr", "A2", 330, 850),
]:
    tid = f"text-for-{aid}"
    a = arrow(aid, fx, fy, [[0, 0], [390 - fx + 220, 240 - fy]],
              color="#2f9e44", sw=2, start_id=sid, end_id="mega", bound_text_id=tid)
    elements.append(a)
    mid_x = fx + (390 - fx + 220) / 2
    mid_y = fy + (240 - fy) / 2
    elements.append(text_bound(aid, mid_x - 15, mid_y - 10, 40, 25,
                               lbl, fontSize=14, color="#2f9e44"))

# Mega → Actuators (going downward)
for aid, eid, lbl, tx, ty in [
    ("arr-mega-relay", "relay", "D7,D8", 300, 1060),
    ("arr-mega-rgb", "rgb-led", "D9-11", 500, 1060),
    ("arr-mega-buzzer", "buzzer", "D12", 250, 1210),
    ("arr-mega-lcd", "lcd", "I2C", 530, 1210),
]:
    tid = f"text-for-{aid}"
    a = arrow(aid, 390, 300, [[0, 0], [tx - 390, ty - 300]],
              color="#e8590c", sw=2, start_id="mega", end_id=eid, bound_text_id=tid)
    elements.append(a)
    mid_x = 390 + (tx - 390) / 2
    mid_y = 300 + (ty - 300) / 2
    elements.append(text_bound(aid, mid_x - 20, mid_y - 10, 50, 25,
                               lbl, fontSize=14, color="#e8590c"))

# Mega → Diode (TX path)
a = arrow("arr-mega-diode", 560, 250, [[0, 0], [390, 200]],
          color="#e03131", sw=2, style="dashed",
          start_id="mega", end_id="diode", bound_text_id="text-for-arr-mega-diode")
elements.append(a)
elements.append(text_bound("arr-mega-diode", 700, 320, 120, 20,
    "TX1 (Pin 18)", fontSize=14, color="#e03131"))

# Diode → ESP (RX2)
a = arrow("arr-diode-esp", 1150, 400, [[0, 0], [70, -120]],
          color="#e03131", sw=2, style="dashed",
          start_id="diode", end_id="esp32", bound_text_id="text-for-arr-diode-esp")
elements.append(a)
elements.append(text_bound("arr-diode-esp", 1160, 320, 120, 20,
    "RX2 (GPIO16)", fontSize=14, color="#e03131"))

# Pullup → ESP
a = arrow("arr-pullup-esp", 1100, 550, [[0, 0], [120, -260]],
          color="#868e96", sw=1, style="dotted",
          start_id="pullup", end_id="esp32", bound_text_id="text-for-arr-pullup-esp")
elements.append(a)
elements.append(text_bound("arr-pullup-esp", 1130, 410, 100, 20,
    "3.3V pull-up", fontSize=13, color="#868e96"))

# ESP → Mega (RX path, horizontal)
a = arrow("arr-esp-mega", 1050, 220, [[-490, 0], [0, 0]],
          color="#9c36b5", sw=2, style="dashed",
          start_id="esp32", end_id="mega", bound_text_id="text-for-arr-esp-mega")
elements.append(a)
elements.append(text_bound("arr-esp-mega", 720, 195, 280, 20,
    "TX2 (GPIO17) → RX1 (Pin 19)", fontSize=14, color="#9c36b5"))

# ESP → FastAPI (WiFi)
a = arrow("arr-esp-fastapi", 1200, 300, [[0, 0], [-80, 570]],
          color="#2f9e44", sw=2,
          start_id="esp32", end_id="fastapi", bound_text_id="text-for-arr-esp-fastapi")
elements.append(a)
elements.append(text_bound("arr-esp-fastapi", 1120, 560, 110, 20,
    "WiFi / MQTT", fontSize=14, color="#2f9e44"))

# FastAPI → PySAD
a = arrow("arr-fastapi-pysad", 1220, 920, [[0, 0], [60, 0]],
          color="#0c8599", sw=2,
          start_id="fastapi", end_id="pysad", bound_text_id="text-for-arr-fastapi-pysad")
elements.append(a)
elements.append(text_bound("arr-fastapi-pysad", 1225, 895, 100, 20,
    "stream data", fontSize=14, color="#0c8599"))

# PySAD → LLM
a = arrow("arr-pysad-llm", 1350, 970, [[0, 0], [-200, 60]],
          color="#9c36b5", sw=2,
          start_id="pysad", end_id="llm", bound_text_id="text-for-arr-pysad-llm")
elements.append(a)
elements.append(text_bound("arr-pysad-llm", 1230, 980, 90, 20,
    "anomaly?", fontSize=14, color="#9c36b5"))

# LLM → RAG
a = arrow("arr-llm-rag", 1220, 1080, [[0, 0], [60, 0]],
          color="#0c8599", sw=2,
          start_id="llm", end_id="rag", bound_text_id="text-for-arr-llm-rag")
elements.append(a)
elements.append(text_bound("arr-llm-rag", 1225, 1055, 100, 20,
    "query policy", fontSize=14, color="#0c8599"))

# LLM → FastAPI (Shed_Load)
a = arrow("arr-llm-fastapi", 1080, 1030, [[0, 0], [0, -60]],
          color="#e03131", sw=2, style="dashed",
          start_id="llm", end_id="fastapi", bound_text_id="text-for-arr-llm-fastapi")
elements.append(a)
elements.append(text_bound("arr-llm-fastapi", 1085, 985, 120, 20,
    "Shed_Load cmd", fontSize=14, color="#e03131"))

# FastAPI → Dashboard
a = arrow("arr-fastapi-dash", 1080, 970, [[0, 0], [80, 230]],
          color="#1971c2", sw=2,
          start_id="fastapi", end_id="dashboard", bound_text_id="text-for-arr-fastapi-dash")
elements.append(a)
elements.append(text_bound("arr-fastapi-dash", 1100, 1080, 90, 20,
    "WebSocket", fontSize=14, color="#1971c2"))

# Power rail arrows
for aid, eid, lbl, ex in [
    ("arr-battery-5v", "rail5v", "5V", 430),
    ("arr-battery-3v", "rail3v", "3.3V", 780),
    ("arr-battery-gnd", "gnd-rail", "GND", 1130),
]:
    tid = f"text-for-{aid}"
    a = arrow(aid, 340, 1630, [[0, 0], [ex - 340, 0]],
              color="#e03131", sw=2,
              start_id="battery", end_id=eid, bound_text_id=tid)
    elements.append(a)
    mid_x = 340 + (ex - 340) / 2
    elements.append(text_bound(aid, mid_x - 20, 1608, 50, 20,
                               lbl, fontSize=14, color="#e03131"))

# ========== LEGEND ==========
elements.append(text_free("legend-title", 60, 1780,
    "LEGEND", fontSize=24, fontFamily=2))
for i, (lid, color, txt) in enumerate([
    ("legend-green", "#2f9e44", "━━  Green solid: Sensor data path (analog/digital inputs)"),
    ("legend-orange", "#e8590c", "━━  Orange solid: Actuator control path (digital outputs)"),
    ("legend-red", "#e03131", "- -  Red dashed: Serial TX path (level-shifted via 1N4148 diode)"),
    ("legend-purple", "#9c36b5", "- -  Purple dashed: Serial RX path (direct 3.3V → 5V, safe)"),
    ("legend-gray", "#868e96", "···  Gray dotted: Pull-up resistor connection"),
    ("legend-blue", "#1971c2", "━━  Blue solid: WebSocket / visualization data"),
    ("legend-cyan", "#0c8599", "━━  Cyan solid: AI pipeline (stream → anomaly → LLM → RAG)"),
]):
    elements.append(text_free(lid, 60, 1825 + i * 35, txt, fontSize=17, fontFamily=2, color=color))

# ========== DEMO SCENARIO ==========
elements.append(rect("demo-box", 750, 1780, 750, 290, "#ffc9c9", "#e03131", opacity=25, strokeWidth=2))
elements.append(text_free("demo-label", 780, 1795,
    "DEMO SCENARIO (Agent Logic)", fontSize=24, fontFamily=2, color="#e03131"))
elements.append(text_free("demo-text", 780, 1840,
    "1. INPUT:  ACS712 detects high current + DHT11 detects high temp\n"
    "2. MEGA:   Sends CSV packet \"230.5, 4.8, 42, 85\" via Serial\n"
    "3. ESP32:  Forwards to FastAPI via WiFi / MQTT\n"
    "4. PySAD:  Flags anomaly → LLM reasons: \"Transformer stress\"\n"
    "5. RAG:    LLM queries ASHRAE load-shedding policy\n"
    "6. ACTION: Shed_P3 or Shed_All command → ESP32 → Mega\n"
    "7. MEGA:   Trips Relay Ch1 (D7) and/or Ch2 (D8), RGB LED, Buzzer",
    fontSize=16, fontFamily=3))

# ========== WRITE FILE ==========
doc = {
    "type": "excalidraw",
    "version": 2,
    "source": "https://excalidraw.com",
    "elements": elements,
    "appState": {"gridSize": None, "viewBackgroundColor": "#ffffff"},
    "files": {}
}

with open("/home/nate/code/final_year_project/circuit-diagram.excalidraw", "w") as f:
    json.dump(doc, f, indent=2, ensure_ascii=False)

types = {}
for e in elements:
    types[e["type"]] = types.get(e["type"], 0) + 1
print(f"Total elements: {len(elements)}")
print(f"Types: {types}")
print("File written successfully!")
