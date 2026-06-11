// ============================================================
// gesture_controller.ino
// Receives single-char commands from Raspberry Pi over Serial
// and drives an L298N motor driver + status LEDs.
//
// Wiring (L298N)
// ─────────────────────────────────────────────────
// L298N IN1  → Arduino pin 5   (Left motor direction A)
// L298N IN2  → Arduino pin 6   (Left motor direction B)
// L298N IN3  → Arduino pin 7   (Right motor direction A)
// L298N IN4  → Arduino pin 8   (Right motor direction B)
// L298N ENA  → Arduino pin 9   (Left  motor PWM speed)
// L298N ENB  → Arduino pin 10  (Right motor PWM speed)
// L298N GND  → Arduino GND + Battery GND
// L298N 12V  → 7–12 V battery +
// L298N 5V   → (optional) → Arduino 5V if jumper present
//
// Status LEDs (optional, great for bench testing)
// ─────────────────────────────────────────────────
// LED_FORWARD  → pin 2  (green)
// LED_REVERSE  → pin 3  (blue)
// LED_LEFT     → pin 4  (yellow)
// LED_RIGHT    → pin 11 (yellow)
// LED_STOP     → pin 12 (red)
// Each LED → 220 Ω resistor → GND
// ============================================================

// ── Motor pins ────────────────────────────────────────────
const uint8_t MOTOR_L_IN1 = 5;
const uint8_t MOTOR_L_IN2 = 6;
const uint8_t MOTOR_R_IN3 = 7;
const uint8_t MOTOR_R_IN4 = 8;
const uint8_t MOTOR_L_EN  = 9;   // PWM
const uint8_t MOTOR_R_EN  = 10;  // PWM

// ── LED pins ──────────────────────────────────────────────
const uint8_t LED_FORWARD = 2;
const uint8_t LED_REVERSE = 3;
const uint8_t LED_LEFT    = 4;
const uint8_t LED_RIGHT   = 11;
const uint8_t LED_STOP    = 12;

// ── Speed (0–255) ─────────────────────────────────────────
const uint8_t MOTOR_SPEED     = 180;   // straight-line speed
const uint8_t MOTOR_TURN_FAST = 200;   // outer wheel during turn
const uint8_t MOTOR_TURN_SLOW = 80;    // inner wheel during turn

// ── State ─────────────────────────────────────────────────
char currentCmd = 'S';   // start stopped

// =============================================================
void setup() {
  Serial.begin(9600);

  // Motor pins
  uint8_t motorPins[] = {
    MOTOR_L_IN1, MOTOR_L_IN2,
    MOTOR_R_IN3, MOTOR_R_IN4,
    MOTOR_L_EN,  MOTOR_R_EN
  };
  for (uint8_t pin : motorPins) {
    pinMode(pin, OUTPUT);
    digitalWrite(pin, LOW);
  }

  // LED pins
  uint8_t ledPins[] = {
    LED_FORWARD, LED_REVERSE, LED_LEFT, LED_RIGHT, LED_STOP
  };
  for (uint8_t pin : ledPins) {
    pinMode(pin, OUTPUT);
    digitalWrite(pin, LOW);
  }

  execStop();   // start in safe state
  Serial.println("Gesture Controller ready. Waiting for commands …");
}

// =============================================================
void loop() {
  if (Serial.available() > 0) {
    // Read until newline (main.py sends "F\n", "B\n", etc.)
    String line = Serial.readStringUntil('\n');
    line.trim();

    if (line.length() == 0) return;

    char cmd = line.charAt(0);

    // Only act if the command changed (Arduino-side dedup)
    if (cmd != currentCmd) {
      currentCmd = cmd;
      Serial.print("CMD: ");
      Serial.println(cmd);
      dispatchCommand(cmd);
    }
  }
}

// =============================================================
// Command dispatcher
// =============================================================
void dispatchCommand(char cmd) {
  clearLEDs();
  switch (cmd) {
    case 'F': execForward(); break;
    case 'B': execReverse(); break;
    case 'L': execLeft();    break;
    case 'R': execRight();   break;
    case 'S': execStop();    break;
    default:
      Serial.print("Unknown command: ");
      Serial.println(cmd);
      execStop();
      break;
  }
}

// =============================================================
// Motor primitives
// =============================================================

void execForward() {
  // Left motor → forward
  digitalWrite(MOTOR_L_IN1, HIGH);
  digitalWrite(MOTOR_L_IN2, LOW);
  analogWrite(MOTOR_L_EN, MOTOR_SPEED);

  // Right motor → forward
  digitalWrite(MOTOR_R_IN3, HIGH);
  digitalWrite(MOTOR_R_IN4, LOW);
  analogWrite(MOTOR_R_EN, MOTOR_SPEED);

  digitalWrite(LED_FORWARD, HIGH);
  Serial.println("FORWARD");
}

void execReverse() {
  // Left motor → backward
  digitalWrite(MOTOR_L_IN1, LOW);
  digitalWrite(MOTOR_L_IN2, HIGH);
  analogWrite(MOTOR_L_EN, MOTOR_SPEED);

  // Right motor → backward
  digitalWrite(MOTOR_R_IN3, LOW);
  digitalWrite(MOTOR_R_IN4, HIGH);
  analogWrite(MOTOR_R_EN, MOTOR_SPEED);

  digitalWrite(LED_REVERSE, HIGH);
  Serial.println("REVERSE");
}

void execLeft() {
  // Left motor slower / reverse, right motor faster
  digitalWrite(MOTOR_L_IN1, LOW);
  digitalWrite(MOTOR_L_IN2, HIGH);
  analogWrite(MOTOR_L_EN, MOTOR_TURN_SLOW);

  digitalWrite(MOTOR_R_IN3, HIGH);
  digitalWrite(MOTOR_R_IN4, LOW);
  analogWrite(MOTOR_R_EN, MOTOR_TURN_FAST);

  digitalWrite(LED_LEFT, HIGH);
  Serial.println("LEFT");
}

void execRight() {
  // Left motor faster, right motor slower / reverse
  digitalWrite(MOTOR_L_IN1, HIGH);
  digitalWrite(MOTOR_L_IN2, LOW);
  analogWrite(MOTOR_L_EN, MOTOR_TURN_FAST);

  digitalWrite(MOTOR_R_IN3, LOW);
  digitalWrite(MOTOR_R_IN4, HIGH);
  analogWrite(MOTOR_R_EN, MOTOR_TURN_SLOW);

  digitalWrite(LED_RIGHT, HIGH);
  Serial.println("RIGHT");
}

void execStop() {
  // Brake both motors (both inputs HIGH = fast brake on L298N)
  digitalWrite(MOTOR_L_IN1, LOW);
  digitalWrite(MOTOR_L_IN2, LOW);
  analogWrite(MOTOR_L_EN, 0);

  digitalWrite(MOTOR_R_IN3, LOW);
  digitalWrite(MOTOR_R_IN4, LOW);
  analogWrite(MOTOR_R_EN, 0);

  digitalWrite(LED_STOP, HIGH);
  Serial.println("STOP");
}

// =============================================================
// LED helpers
// =============================================================
void clearLEDs() {
  uint8_t leds[] = {LED_FORWARD, LED_REVERSE, LED_LEFT, LED_RIGHT, LED_STOP};
  for (uint8_t led : leds) {
    digitalWrite(led, LOW);
  }
}
