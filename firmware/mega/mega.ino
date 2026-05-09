/*
 * Arduino Mega 2560 Firmware — SimulIDE Version
 * Smart Power Outage & Grid Health Monitoring System
 *
 * In SimulIDE: potentiometers on A0-A2 simulate sensors.
 * Serial0 (USB) connects via virtual port to the
 * Python bridge, which replaces the ESP32 gateway.
 * Hd44780 LCD shows real-time sensor data and status.
 */

#include <LiquidCrystal.h>

// --- Pin Definitions ---
#define VOLT_POT_PIN  A0    // Potentiometer simulating ZMPT101B
#define CURR_POT_PIN  A1    // Potentiometer simulating ACS712
#define TEMP_POT_PIN  A2    // Potentiometer simulating DHT11 temp
#define RELAY1_PIN    7     // Relay Ch1: Priority 3 load (e.g. water heater)
#define RELAY2_PIN    8     // Relay Ch2: Priority 2 load (e.g. AC unit)
#define LED_R_PIN     9     // RGB red pin
#define LED_G_PIN     10    // RGB green pin
#define LED_B_PIN     11    // RGB blue pin
#define BUZZER_PIN    12    // Active buzzer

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

// --- LCD Update ---
void updateLCD() {
  lcd.clear();

  // Line 1: sensor readings
  lcd.setCursor(0, 0);
  lcd.print("V:");
  lcd.print(lastVoltage, 0);
  lcd.print(" I:");
  lcd.print(lastCurrent, 1);
  lcd.print(" T:");
  lcd.print(lastTemp, 0);

  // Line 2: state and relay status
  lcd.setCursor(0, 1);
  lcd.print(currentState);
  lcd.print(" ");
  lcd.print(relay1On ? "1:ON " : "1:OFF");
  lcd.print(" ");
  lcd.print(relay2On ? "2:ON" : "2:OFF");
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

// --- Process Commands from Bridge ---
void processCommand(String cmd) {
  cmd.trim();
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
    Serial.println("[STATUS] CRITICAL — Both relays OFF");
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
    Serial.println("[STATUS] WARNING — Relay 1 (P3 load) OFF");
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

void setup() {
  Serial.begin(9600);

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

  Serial.println("=== Grid Health Monitor - Mega (SimulIDE) ===");
  Serial.println("Turn potentiometers to change sensor values:");
  Serial.println("  A0 = Voltage (150-280V)");
  Serial.println("  A1 = Current (0-8A)");
  Serial.println("  A2 = Temperature (15-55C)");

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

    int rawV = analogRead(VOLT_POT_PIN);
    int rawI = analogRead(CURR_POT_PIN);
    int rawT = analogRead(TEMP_POT_PIN);

    lastVoltage     = map(rawV, 0, 1023, 1500, 2800) / 10.0;
    lastCurrent     = map(rawI, 0, 1023, 0, 80) / 10.0;
    lastTemp        = map(rawT, 0, 1023, 150, 550) / 10.0;
    float humidity   = 60.0;

    Serial.print(lastVoltage, 1);
    Serial.print(",");
    Serial.print(lastCurrent, 1);
    Serial.print(",");
    Serial.print(lastTemp, 1);
    Serial.print(",");
    Serial.println(humidity, 1);

    updateLCD();
  }

  // Read only the latest command, discard stale buffered ones
  String cmd = "";
  while (Serial.available()) {
    cmd = Serial.readStringUntil('\n');
  }
  if (cmd.length() > 0) {
    processCommand(cmd);
  }
}
