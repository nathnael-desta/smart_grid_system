/*
 * ESP32 Firmware for Smart Power Outage & Grid Health Monitoring System
 *
 * For Wokwi simulation: connects to "Wokwi-GUEST" WiFi,
 * then opens a WebSocket to the FastAPI backend.
 *
 * In simulation mode: generates mock sensor data.
 * In production: reads CSV from Arduino Mega via Serial2.
 */

#include <WiFi.h>
#include <WebSocketsClient.h>
#include <ArduinoJson.h>

// --- Configuration ---
const char* WIFI_SSID     = "test";               // Phone hotspot name
const char* WIFI_PASSWORD  = "twentyone";          // Phone hotspot password

// When running via Wokwi gateway, host.wokwi.internal resolves to your PC
const char* WS_HOST = "10.142.166.151";            // Your PC's IP on the hotspot
const int   WS_PORT = 8000;
const char* WS_PATH = "/ws/esp32";

// Serial2 pins for Mega communication
#define RX2_PIN 16  // GPIO16 = RX2 (from Mega TX1 via diode)
#define TX2_PIN 17  // GPIO17 = TX2 (to Mega RX1 direct)

// --- Globals ---
WebSocketsClient webSocket;
bool wsConnected = false;
unsigned long lastSendTime = 0;
const unsigned long SEND_INTERVAL = 2000; // ms between readings

// Simulation mode (no Mega connected in Wokwi)
bool simulationMode = false;
float simVoltage = 230.0;
float simCurrent = 1.2;
float simTemp = 28.0;
float simHumidity = 60.0;
int simCycle = 0;

// Real Mega data (continuously updated from Serial2)
float megaVoltage = 0, megaCurrent = 0, megaTemp = 0, megaHumidity = 0;
bool megaHasData = false;

// --- WebSocket Event Handler ---
void webSocketEvent(WStype_t type, uint8_t * payload, size_t length) {
  switch (type) {
    case WStype_DISCONNECTED:
      Serial.println("[WS] Disconnected!");
      wsConnected = false;
      break;

    case WStype_CONNECTED:
      Serial.printf("[WS] Connected to ws://%s:%d%s\n", WS_HOST, WS_PORT, WS_PATH);
      wsConnected = true;
      break;

    case WStype_TEXT: {
      Serial.printf("[WS] Received: %s\n", payload);

      // Parse server response
      JsonDocument doc;
      DeserializationError err = deserializeJson(doc, payload, length);
      if (err) {
        Serial.printf("[WS] JSON parse error: %s\n", err.c_str());
        break;
      }

      const char* action = doc["action"] | "NONE";
      const char* led = doc["led"] | "GREEN";

      if (strcmp(action, "SHED_ALL") == 0) {
        Serial.println("[!!] SERVER COMMAND: SHED_ALL (both relays OFF)");
        Serial.println("     -> LED: RED, Buzzer: 2s");
        Serial2.println("CMD:SHED_ALL");
      } else if (strcmp(action, "SHED_P3") == 0) {
        Serial.println("[!] SERVER COMMAND: SHED_P3 (relay 1 OFF)");
        Serial.println("     -> LED: YELLOW, Buzzer: short");
        Serial2.println("CMD:SHED_P3");
      } else {
        Serial2.println("CMD:NORMAL");
      }
      break;
    }

    case WStype_ERROR:
      Serial.println("[WS] Error!");
      break;

    default:
      break;
  }
}

// --- Generate simulated sensor data ---
void getSimulatedData(float &voltage, float &current, float &temp, float &humidity) {
  simCycle++;

  // Normal operation for first 20 cycles
  if (simCycle < 20) {
    voltage = 228.0 + random(-30, 30) / 10.0;
    current = 1.0 + random(0, 15) / 10.0;
    temp = 26.0 + random(-20, 30) / 10.0;
    humidity = 55.0 + random(-50, 50) / 10.0;
  }
  // Simulate anomaly: high current + high temp (cycles 20-30)
  else if (simCycle < 30) {
    voltage = 225.0 + random(-50, 50) / 10.0;
    current = 4.8 + random(0, 10) / 10.0;  // Over threshold!
    temp = 42.0 + random(0, 30) / 10.0;     // Over threshold!
    humidity = 80.0 + random(0, 50) / 10.0;
  }
  // Return to normal
  else {
    simCycle = 0; // Reset cycle
    voltage = 230.0 + random(-20, 20) / 10.0;
    current = 1.2 + random(0, 10) / 10.0;
    temp = 27.0 + random(-15, 15) / 10.0;
    humidity = 58.0 + random(-30, 30) / 10.0;
  }
}

// --- Parse CSV from Mega: "voltage,current,temp,humidity" ---
bool parseMegaCSV(String csv, float &voltage, float &current, float &temp, float &humidity) {
  int c1 = csv.indexOf(',');
  int c2 = csv.indexOf(',', c1 + 1);
  int c3 = csv.indexOf(',', c2 + 1);
  if (c1 < 0 || c2 < 0 || c3 < 0) return false;

  voltage = csv.substring(0, c1).toFloat();
  current = csv.substring(c1 + 1, c2).toFloat();
  temp = csv.substring(c2 + 1, c3).toFloat();
  humidity = csv.substring(c3 + 1).toFloat();
  return true;
}

// --- Setup ---
void setup() {
  Serial.begin(115200);
  Serial2.begin(9600, SERIAL_8N1, RX2_PIN, TX2_PIN);
  Serial2.setTimeout(10);

  Serial.println("\n========================================");
  Serial.println("  Smart Grid Monitor - ESP32 Gateway");
  Serial.println("========================================\n");

  // Connect to WiFi
  Serial.printf("Connecting to WiFi: %s", WIFI_SSID);
  WiFi.begin(WIFI_SSID, WIFI_PASSWORD);
  while (WiFi.status() != WL_CONNECTED) {
    delay(500);
    Serial.print(".");
  }
  Serial.printf("\nWiFi connected! IP: %s\n", WiFi.localIP().toString().c_str());

  // Connect WebSocket
  Serial.printf("Connecting WebSocket to %s:%d%s\n", WS_HOST, WS_PORT, WS_PATH);
  webSocket.begin(WS_HOST, WS_PORT, WS_PATH);
  webSocket.onEvent(webSocketEvent);
  webSocket.setReconnectInterval(3000);
}

// --- Main Loop ---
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
