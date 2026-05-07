/*
 * Arduino Mega 2560 Firmware — SimulIDE Version
 * Smart Power Outage & Grid Health Monitoring System
 *
 * In SimulIDE: potentiometers on A0-A2 simulate sensors.
 * Serial0 (USB) connects via socat virtual port to the
 * Python bridge, which replaces the ESP32 gateway.
 *
 * SimulIDE doesn't have DHT11 or I2C LCD components,
 * so temperature/humidity are derived from A2 pot,
 * and status is shown via LEDs + serial output.
 */

// --- Pin Definitions ---
#define VOLT_POT_PIN  A0    // Potentiometer simulating ZMPT101B
#define CURR_POT_PIN  A1    // Potentiometer simulating ACS712
#define TEMP_POT_PIN  A2    // Potentiometer simulating DHT11 temp
#define RELAY1_PIN    7     // Relay Ch1: Priority 3 load (e.g. water heater)
#define RELAY2_PIN    8     // Relay Ch2: Priority 2 load (e.g. AC unit)
#define LED_R_PIN     9     // RGB red pin
#define LED_G_PIN     10    // RGB green pin
#define LED_B_PIN     11    // Blue LED (or RGB blue)
#define BUZZER_PIN    12    // Active buzzer

// --- Sensor Scaling ---
// Pots give 0-1023 ADC. We map to realistic ranges:
//   A0: 0-1023 → 150V - 280V  (voltage)
//   A1: 0-1023 → 0A - 8A      (current)
//   A2: 0-1023 → 15°C - 55°C  (temperature)
//   Humidity is fixed at 60% (no 4th pot needed)

// --- State ---
unsigned long lastSendTime = 0;
const unsigned long SEND_INTERVAL = 2000;  // Send every 2 seconds
bool relay1On = true;  // Priority 3 load (shed first)
bool relay2On = true;  // Priority 2 load (shed on critical)
unsigned long buzzerOffTime = 0;
bool buzzerActive = false;

// --- LED Control ---
void setLED(const char* color) {
  Serial.print("[LED] Setting: ");
  Serial.print(color);
  Serial.print(" R(D");
  Serial.print(LED_R_PIN);
  Serial.print(")=");
  if (strcmp(color, "RED") == 0) {
    digitalWrite(LED_R_PIN, HIGH);
    digitalWrite(LED_G_PIN, LOW);
    digitalWrite(LED_B_PIN, LOW);
    Serial.print("HIGH G(D");
    Serial.print(LED_G_PIN);
    Serial.println(")=LOW");
  } else if (strcmp(color, "YELLOW") == 0) {
    digitalWrite(LED_R_PIN, HIGH);
    digitalWrite(LED_G_PIN, HIGH);
    digitalWrite(LED_B_PIN, LOW);
    Serial.print("HIGH G(D");
    Serial.print(LED_G_PIN);
    Serial.println(")=HIGH");
  } else { // GREEN
    digitalWrite(LED_R_PIN, LOW);
    digitalWrite(LED_G_PIN, HIGH);
    digitalWrite(LED_B_PIN, LOW);
    Serial.print("LOW G(D");
    Serial.print(LED_G_PIN);
    Serial.println(")=HIGH");
  }
}

// --- Process Commands from Bridge ---
void processCommand(String cmd) {
  cmd.trim();
  if (cmd == "CMD:SHED_ALL") {
    digitalWrite(RELAY1_PIN, LOW);
    digitalWrite(RELAY2_PIN, LOW);
    relay1On = false;
    relay2On = false;
    setLED("RED");
    digitalWrite(BUZZER_PIN, HIGH);
    buzzerActive = true;
    buzzerOffTime = millis() + 2000;
    Serial.println("[STATUS] CRITICAL — Both relays OFF, Buzzer on");
  } else if (cmd == "CMD:SHED_P3") {
    digitalWrite(RELAY1_PIN, LOW);
    relay1On = false;
    setLED("YELLOW");
    digitalWrite(BUZZER_PIN, HIGH);
    buzzerActive = true;
    buzzerOffTime = millis() + 500;
    Serial.println("[STATUS] WARNING — Relay 1 (P3 load) OFF");
  } else if (cmd == "CMD:NORMAL") {
    if (!relay1On) {
      digitalWrite(RELAY1_PIN, HIGH);
      relay1On = true;
    }
    if (!relay2On) {
      digitalWrite(RELAY2_PIN, HIGH);
      relay2On = true;
    }
    setLED("GREEN");
    Serial.println("[STATUS] NORMAL — Both relays ON");
  }
}

void setup() {
  Serial.begin(9600);  // Connects to virtual serial port via socat

  pinMode(RELAY1_PIN, OUTPUT);
  pinMode(RELAY2_PIN, OUTPUT);
  pinMode(LED_R_PIN, OUTPUT);
  pinMode(LED_G_PIN, OUTPUT);
  pinMode(LED_B_PIN, OUTPUT);
  pinMode(BUZZER_PIN, OUTPUT);

  digitalWrite(RELAY1_PIN, HIGH);  // Both relays ON at start
  digitalWrite(RELAY2_PIN, HIGH);
  setLED("GREEN");

  Serial.println("=== Grid Health Monitor - Mega (SimulIDE) ===");
  Serial.println("Turn potentiometers to change sensor values:");
  Serial.println("  A0 = Voltage (150-280V)");
  Serial.println("  A1 = Current (0-8A)");
  Serial.println("  A2 = Temperature (15-55C)");
}

void loop() {
  // Non-blocking buzzer off
  if (buzzerActive && millis() >= buzzerOffTime) {
    digitalWrite(BUZZER_PIN, LOW);
    buzzerActive = false;
  }

  // Send sensor data at interval
  if (millis() - lastSendTime > SEND_INTERVAL) {
    lastSendTime = millis();

    int rawV = analogRead(VOLT_POT_PIN);
    int rawI = analogRead(CURR_POT_PIN);
    int rawT = analogRead(TEMP_POT_PIN);

    float voltage     = map(rawV, 0, 1023, 1500, 2800) / 10.0;
    float current     = map(rawI, 0, 1023, 0, 80) / 10.0;
    float temperature = map(rawT, 0, 1023, 150, 550) / 10.0;
    float humidity    = 60.0;

    Serial.print(voltage, 1);
    Serial.print(",");
    Serial.print(current, 1);
    Serial.print(",");
    Serial.print(temperature, 1);
    Serial.print(",");
    Serial.println(humidity, 1);
  }

  // Read only the latest command, discard stale buffered ones
  String cmd = "";
  while (Serial.available()) {
    cmd = Serial.readStringUntil('\n');
  }
  if (cmd.length() > 0) {
    Serial.print("[DEBUG] Got: '");
    Serial.print(cmd);
    Serial.print("' len=");
    Serial.println(cmd.length());
    processCommand(cmd);
  }
}
