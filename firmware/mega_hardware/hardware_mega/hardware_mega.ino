/*
 * Arduino Mega 2560 Firmware
 * Smart Power Outage & Grid Health Monitoring System
 *
 * Supports two modes (toggle the #define below):
 *   SIMULATION: Serial0 talks to SimulIDE bridge (pins 0/1)
 *   HARDWARE:   Serial1 talks to ESP32 (pins 18/19), Serial0 for USB debug
 */

#include <LiquidCrystal.h>

// ============================================================
// MODE SELECTION — uncomment ONE of these:
// ============================================================
// #define MODE_SIMULATION   // SimulIDE: uses Serial0 (pins 0/1)
#define MODE_HARDWARE  // Real hardware: uses Serial1 (pins 18/19) to ESP32
// ============================================================

#ifdef MODE_HARDWARE
  #define ESP_SERIAL Serial1
  #define ESP_BAUD   9600
#else
  #define ESP_SERIAL Serial
  #define ESP_BAUD   9600
#endif

// --- Pin Definitions ---
#define VOLT_POT_PIN  A0
#define CURR_POT_PIN  A1
#define TEMP_POT_PIN  A2
#define RELAY1_PIN    7
#define RELAY2_PIN    8
#define LED_R_PIN     9
#define LED_G_PIN     10
#define LED_B_PIN     11
#define BUZZER_PIN    12

// LCD pins: RS=2, EN=3, D4=4, D5=5, D6=6, D7=13
#define LCD_RS  2
#define LCD_EN  3
#define LCD_D4  4
#define LCD_D5  5
#define LCD_D6  6
#define LCD_D7  13

LiquidCrystal lcd(LCD_RS, LCD_EN, LCD_D4, LCD_D5, LCD_D6, LCD_D7);

// --- State ---
unsigned long lastSendTime = 0;
const unsigned long SEND_INTERVAL = 2000;
bool relay1On = true;
bool relay2On = true;
unsigned long buzzerOffTime = 0;
bool buzzerActive = false;
unsigned long lastBuzzerReminder = 0;
const unsigned long BUZZER_REMINDER_INTERVAL = 10000;
const char* currentState = "NORM";
const char* prevState = "NORM";
float lastVoltage = 0;
float lastCurrent = 0;
float lastTemp = 0;
float lastHumidity = 60.0;
float tempOffset = 0;

// --- LCD Update ---
void updateLCD() {
  lcd.clear();

  lcd.setCursor(0, 0);
  lcd.print(lastVoltage, 0);
  lcd.print("V ");
  lcd.print(lastCurrent, 1);
  lcd.print("A ");
  lcd.print(lastTemp, 0);
  lcd.print("C");

  lcd.setCursor(0, 1);
  lcd.print(currentState);
  lcd.print(" ");
  lcd.print(relay1On ? "R1:ON " : "R1:OF ");
  lcd.print(relay2On ? "R2:ON" : "R2:OF");
}

// --- LED Control ---
void setLED(const char* color) {
  if (strcmp(color, "RED") == 0) {
    digitalWrite(LED_R_PIN, HIGH);
    digitalWrite(LED_G_PIN, LOW);
    digitalWrite(LED_B_PIN, LOW);
  } else if (strcmp(color, "YELLOW") == 0) {
    digitalWrite(LED_R_PIN, HIGH);
    digitalWrite(LED_G_PIN, HIGH);
    digitalWrite(LED_B_PIN, LOW);
  } else {
    digitalWrite(LED_R_PIN, LOW);
    digitalWrite(LED_G_PIN, HIGH);
    digitalWrite(LED_B_PIN, LOW);
  }
}

// --- Process Commands ---
void processCommand(String cmd) {
  cmd.trim();
  String reason = "";
  if (cmd.startsWith("CMD:SHED_ALL:") || cmd.startsWith("CMD:SHED_P3:")) {
    int sep = cmd.indexOf(':', 4);
    reason = cmd.substring(sep + 1);
    cmd = cmd.substring(0, sep);
  }
  if (cmd == "CMD:SHED_ALL") {
    digitalWrite(RELAY1_PIN, HIGH);
    digitalWrite(RELAY2_PIN, HIGH);
    relay1On = false;
    relay2On = false;
    setLED("RED");
    if (strcmp(prevState, "CRIT") != 0) {
      digitalWrite(BUZZER_PIN, HIGH);
      buzzerActive = true;
      buzzerOffTime = millis() + 500;
      lastBuzzerReminder = millis();
    }
    currentState = "CRIT";
    Serial.print("[STATUS] CRITICAL — Both relays OFF | ");
    Serial.println(reason);
  } else if (cmd == "CMD:SHED_P3") {
    digitalWrite(RELAY1_PIN, HIGH);
    relay1On = false;
    setLED("YELLOW");
    if (strcmp(prevState, "WARN") != 0) {
      digitalWrite(BUZZER_PIN, HIGH);
      buzzerActive = true;
      buzzerOffTime = millis() + 200;
      lastBuzzerReminder = millis();
    }
    currentState = "WARN";
    Serial.print("[STATUS] WARNING — Relay 1 OFF | ");
    Serial.println(reason);
  } else if (cmd == "CMD:NORMAL") {
    if (!relay1On) {
      digitalWrite(RELAY1_PIN, LOW);
      relay1On = true;
    }
    if (!relay2On) {
      digitalWrite(RELAY2_PIN, LOW);
      relay2On = true;
    }
    setLED("GREEN");
    currentState = "NORM";
    Serial.println("[STATUS] NORMAL — Both relays ON");
  }
  prevState = currentState;
  updateLCD();
}

// --- Real Sensor Reading (Hardware mode) ---
#ifdef MODE_HARDWARE
float readVcc() {
  ADMUX = _BV(REFS0) | _BV(MUX4) | _BV(MUX3) | _BV(MUX2) | _BV(MUX1);
  delay(2);
  ADCSRA |= _BV(ADSC);
  while (bit_is_set(ADCSRA, ADSC));
  long result = ADCL;
  result |= ADCH << 8;
  return 1.1 * 1023.0 / result;
}

float readVoltageRMS() {
  const int samples = 200;
  const float vRef = readVcc();
  const float adcMax = 1023.0;
  const float sensitivity = 0.00194;

  // First pass: find actual DC center (pot shifts bias away from 2.5V)
  long sum = 0;
  for (int i = 0; i < samples; i++) {
    sum += analogRead(VOLT_POT_PIN);
    delayMicroseconds(100);
  }
  float center = sum / (float)samples;

  // Second pass: RMS relative to actual center
  long sumSq = 0;
  for (int i = 0; i < samples; i++) {
    int raw = analogRead(VOLT_POT_PIN);
    float centered = (raw - center) * (vRef / adcMax);
    sumSq += (long)((centered * 1000) * (centered * 1000));
    delayMicroseconds(100);
  }
  float rms = sqrt(sumSq / (float)samples) / 1000.0;
  return rms / sensitivity;
}

float readCurrentRMS() {
  const int samples = 1000;
  const float vRef = readVcc();
  const float adcMax = 1023.0;
  const float sensitivity = 0.021; // 30A model, calibrated against 1100W load
  long sumSq = 0;
  int minVal = 1023, maxVal = 0;
  for (int i = 0; i < samples; i++) {
    int raw = analogRead(CURR_POT_PIN);
    if (raw < minVal) minVal = raw;
    if (raw > maxVal) maxVal = raw;
    float centered = (raw - 512) * (vRef / adcMax);
    sumSq += (long)((centered * 1000) * (centered * 1000));
    delayMicroseconds(100);
  }
  float rms = sqrt(sumSq / (float)samples) / 1000.0;
  float amps = rms / sensitivity;
  return amps < 0.2 ? 0.0 : amps;
}

float readTemperature() {
  long sum = 0;
  for (int i = 0; i < 100; i++) {
    sum += analogRead(TEMP_POT_PIN);
    delayMicroseconds(200);
  }
  float avg = sum / 100.0;
  return avg * (readVcc() / 1023.0) * 100.0 - tempOffset;
}
#endif

void setup() {
  Serial.begin(9600);
#ifdef MODE_HARDWARE
  Serial1.begin(ESP_BAUD);
  Serial.println("=== Grid Health Monitor - Mega (HARDWARE) ===");
  Serial.println("Serial1 -> ESP32, Serial0 -> USB Debug");
#else
  Serial.println("=== Grid Health Monitor - Mega (SIMULATION) ===");
#endif
  Serial.println("Sensor inputs: A0=Voltage, A1=Current, A2=Temperature");

  lcd.begin(16, 2);
  lcd.print("Grid Monitor");
  lcd.setCursor(0, 1);
  lcd.print("Starting...");

  pinMode(RELAY1_PIN, OUTPUT);
  pinMode(RELAY2_PIN, OUTPUT);
  pinMode(LED_R_PIN, OUTPUT);
  pinMode(LED_G_PIN, OUTPUT);
  pinMode(LED_B_PIN, OUTPUT);
  pinMode(BUZZER_PIN, OUTPUT);

  digitalWrite(RELAY1_PIN, LOW);
  digitalWrite(RELAY2_PIN, LOW);
  setLED("GREEN");

#ifdef MODE_HARDWARE
  delay(1000);
  long tempSum = 0;
  for (int i = 0; i < 200; i++) {
    tempSum += analogRead(TEMP_POT_PIN);
    delay(5);
  }
  float rawTemp = (tempSum / 200.0) * (readVcc() / 1023.0) * 100.0;
  tempOffset = rawTemp - 20.0;
  Serial.print("Temp auto-cal offset: ");
  Serial.println(tempOffset);
#endif

  delay(1000);
  currentState = "NORM";
  updateLCD();
}

void loop() {
  // Non-blocking buzzer off
  if (buzzerActive && millis() >= buzzerOffTime) {
    digitalWrite(BUZZER_PIN, LOW);
    buzzerActive = false;
  }

  // Periodic buzzer reminder while in abnormal state
  if (!buzzerActive && strcmp(currentState, "NORM") != 0
      && millis() - lastBuzzerReminder >= BUZZER_REMINDER_INTERVAL) {
    lastBuzzerReminder = millis();
    digitalWrite(BUZZER_PIN, HIGH);
    buzzerActive = true;
    buzzerOffTime = millis() + (strcmp(currentState, "CRIT") == 0 ? 300 : 150);
  }

  // Send sensor data at interval
  if (millis() - lastSendTime > SEND_INTERVAL) {
    lastSendTime = millis();

#ifdef MODE_HARDWARE
    float v = readVoltageRMS();
    if (lastVoltage > 0 && abs(v - lastVoltage) > 40) {
      v = readVoltageRMS();
    }
    lastVoltage = v;
    lastCurrent = readCurrentRMS();
    lastTemp = readTemperature();
    float humidity = lastHumidity;
#else
    int rawV = analogRead(VOLT_POT_PIN);
    int rawI = analogRead(CURR_POT_PIN);
    int rawT = analogRead(TEMP_POT_PIN);
    lastVoltage     = map(rawV, 0, 1023, 1500, 2800) / 10.0;
    lastCurrent     = map(rawI, 0, 1023, 0, 80) / 10.0;
    lastTemp        = map(rawT, 0, 1023, 150, 550) / 10.0;
    float humidity   = 60.0;
#endif

    // Send CSV to bridge/ESP32
    ESP_SERIAL.print(lastVoltage, 1);
    ESP_SERIAL.print(",");
    ESP_SERIAL.print(lastCurrent, 1);
    ESP_SERIAL.print(",");
    ESP_SERIAL.print(lastTemp, 1);
    ESP_SERIAL.print(",");
    ESP_SERIAL.println(humidity, 1);

#ifdef MODE_HARDWARE
    // Echo to USB debug
    Serial.print("[TX1] ");
    Serial.print(lastVoltage, 1);
    Serial.print(",");
    Serial.print(lastCurrent, 1);
    Serial.print(",");
    Serial.print(lastTemp, 1);
    Serial.print(",");
    Serial.println(humidity, 1);
#endif

    updateLCD();
  }

  // Read only the latest command, discard stale buffered ones
  String cmd = "";
  while (ESP_SERIAL.available()) {
    cmd = ESP_SERIAL.readStringUntil('\n');
  }
  if (cmd.length() > 0) {
#ifdef MODE_HARDWARE
    Serial.print("[RX1] ");
    Serial.println(cmd);
#endif
    processCommand(cmd);
  }
}
