/*
 * Outdoor Cat Food Dispenser (v2) — Bench-Test Firmware
 * =====================================================
 * Board:    Seeed Studio XIAO ESP32C3
 *           (Arduino IDE: Tools -> Board -> esp32 -> XIAO_ESP32C3)
 *           (IMPORTANT:   Tools -> USB CDC On Boot -> Enabled)
 *
 * Hardware:
 *   - Motor Driver: IRLU7843 N-Channel MOSFET (low-side switch on GM16-050)
 *                   with R1 (220 Ohm) gate resistor, R2 (10 kOhm) D3->GND pull-down,
 *                   and MANDATORY flyback diode D2 (1N5819 / 1N4007) across motor!
 *   - Hall Sensor:  Bare TO-92 A3144 (Pin 1 VCC -> 5.0V, Pin 2 GND -> GND,
 *                   Pin 3 OUT -> D2 with R3 10 kOhm pull-up strictly to 3V3!)
 *   - Microswitch:  SW2 (NO -> D1, COM -> GND, uses internal INPUT_PULLUP)
 *
 * Behavior:
 *   - Press SW2 microswitch once -> dispenses ONE full round (6 Hall pulses =
 *     1 full 360 deg revolution = 5 kibble pockets on Option 1B comb rotor).
 *   - Press SW2 again while running -> immediate emergency stop.
 *   - While idle, turning the 48T gear by hand prints every Hall trigger so
 *     you can verify all 6 magnets before plugging in the motor.
 *   - Serial Monitor (115200 baud) commands:
 *       f = feed 1 round | j = jog motor 300 ms | s = stop | h = status
 */

#include <Arduino.h>

// ===================== PIN DEFINITIONS (XIAO ESP32C3) =====================
#ifndef D1
  #define D1 3   // GPIO3 (RTC-capable, non-strapping)
#endif
#ifndef D2
  #define D2 4   // GPIO4 (RTC-capable, non-strapping)
#endif
#ifndef D3
  #define D3 5   // GPIO5 (RTC-capable, non-strapping)
#endif

constexpr uint8_t PIN_BTN   = D1;  // SW2 Microswitch (NO -> D1, COM -> GND)
constexpr uint8_t PIN_HALL  = D2;  // A3144 OUT (10 kOhm pull-up to 3V3, active-LOW)
constexpr uint8_t PIN_MOTOR = D3;  // IRLU7843 Gate via 220 Ohm (active-HIGH)

// ===================== TUNABLE PARAMETERS =================================
// 07_Gear_Driven_48T holds 6 magnets (60 deg apart).
// 6 pulses = 1 full 360 deg revolution = 5 pockets of the Option 1B comb rotor.
constexpr uint32_t PULSES_PER_ROUND   = 6;

// Motor speed (0..255). 255 = 100% full battery voltage (pure digital ON/OFF).
// Lower (e.g. 160..200) if the GM16-050 spins faster than desired on 2S (7.4V).
constexpr uint8_t  MOTOR_PWM_DUTY     = 255;

// Hall pulse blanking window (ms) — blocks magnetic chatter & brush turn-on noise.
// 80 ms allows up to ~125 RPM at the 48T gear (500 RPM at GM16-050 shaft).
constexpr uint32_t HALL_DEBOUNCE_MS   = 80;

// Safety timeout (ms): auto-stops motor if magnets aren't detected or rotor stalls.
constexpr uint32_t FEED_TIMEOUT_MS    = 15000;

// Microswitch debounce time (ms) & direction-check jog duration (ms).
constexpr uint32_t BTN_DEBOUNCE_MS    = 40;
constexpr uint32_t JOG_DURATION_MS    = 300;

// ===================== RUNTIME STATE ======================================
volatile bool     isrFeeding        = false;
volatile uint32_t isrFeedPulses     = 0;
volatile uint32_t isrLastHallUs     = 0;
volatile bool     isrIdleHallEvent  = false;

bool     feedingActive      = false;
uint32_t feedStartMs        = 0;
uint32_t lastReportedPulse  = 0;

bool     jogActive          = false;
uint32_t jogEndMs           = 0;

// Debounced microswitch state
bool     btnRawLast         = HIGH;
bool     btnStableState     = HIGH;
uint32_t btnLastChangeMs    = 0;

// ===================== MOTOR HELPER =======================================
void setMotor(bool on) {
  if (MOTOR_PWM_DUTY >= 255) {
    digitalWrite(PIN_MOTOR, on ? HIGH : LOW);
  } else {
    analogWrite(PIN_MOTOR, on ? MOTOR_PWM_DUTY : 0);
  }
}

// ===================== HALL INTERRUPT (A3144 FALLING EDGE) ================
void IRAM_ATTR onHallFalling() {
  uint32_t nowUs = micros();
  if ((uint32_t)(nowUs - isrLastHallUs) < (HALL_DEBOUNCE_MS * 1000UL)) {
    return;  // Ignore bounce / turn-on EMI spike
  }
  isrLastHallUs = nowUs;

  if (isrFeeding) {
    isrFeedPulses = isrFeedPulses + 1;
  } else {
    isrIdleHallEvent = true;
  }
}

// ===================== FEED / STOP / JOG CONTROL ==========================
void stopMotor(const char* reason) {
  setMotor(false);
  noInterrupts();
  isrFeeding = false;
  uint32_t pulses = isrFeedPulses;
  interrupts();

  if (feedingActive) {
    uint32_t elapsed = millis() - feedStartMs;
    Serial.printf("[FEED] Stopped (%s) — %lu/%lu pulses in %lu ms.\n",
                  reason, (unsigned long)pulses,
                  (unsigned long)PULSES_PER_ROUND,
                  (unsigned long)elapsed);
  } else if (jogActive) {
    Serial.printf("[JOG]  Stopped (%s).\n", reason);
  } else {
    Serial.printf("[STOP] Motor OFF (%s).\n", reason);
  }

  feedingActive = false;
  jogActive     = false;
}

void startFeedRound() {
  if (feedingActive || jogActive) {
    stopMotor("manual abort");
    return;
  }

  Serial.printf("\n[FEED] Starting 1 round (%lu Hall pulses, PWM=%u/255)...\n",
                (unsigned long)PULSES_PER_ROUND, MOTOR_PWM_DUTY);

  noInterrupts();
  isrFeedPulses    = 0;
  isrIdleHallEvent = false;
  isrLastHallUs    = micros();  // Blank turn-on EMI for HALL_DEBOUNCE_MS
  isrFeeding       = true;
  interrupts();

  feedingActive     = true;
  feedStartMs       = millis();
  lastReportedPulse = 0;

  setMotor(true);
}

void startJog() {
  if (feedingActive || jogActive) {
    stopMotor("abort before jog");
    return;
  }
  Serial.printf("\n[JOG]  Running motor for %lu ms (check top vanes sweep +Y toward chute)...\n",
                (unsigned long)JOG_DURATION_MS);
  jogActive = true;
  jogEndMs  = millis() + JOG_DURATION_MS;
  setMotor(true);
}

void printStatus() {
  int btnVal  = digitalRead(PIN_BTN);
  int hallVal = digitalRead(PIN_HALL);
  Serial.println("--------------------------------------------------");
  Serial.printf("State: %s\n", feedingActive ? "FEEDING" : (jogActive ? "JOGGING" : "IDLE"));
  Serial.printf("SW2 Button (D1/GPIO%u): %s\n", PIN_BTN,  btnVal  == LOW ? "PRESSED (LOW)" : "RELEASED (HIGH)");
  Serial.printf("A3144 Hall (D2/GPIO%u): %s\n", PIN_HALL, hallVal == LOW ? "MAGNET DETECTED (LOW)" : "NO MAGNET (HIGH)");
  Serial.printf("Config: PULSES_PER_ROUND=%lu, MOTOR_PWM_DUTY=%u/255, TIMEOUT=%lu ms\n",
                (unsigned long)PULSES_PER_ROUND, MOTOR_PWM_DUTY, (unsigned long)FEED_TIMEOUT_MS);
  Serial.println("Commands: [f] feed 1 round | [j] jog 300ms | [s] stop | [h] status");
  Serial.println("--------------------------------------------------");
}

// ===================== SETUP ==============================================
void setup() {
  // 1. Force motor MOSFET OFF immediately on boot
  pinMode(PIN_MOTOR, OUTPUT);
  setMotor(false);

  // 2. Configure microswitch & A3144 Hall input
  pinMode(PIN_BTN, INPUT_PULLUP);
  // External 10 kOhm pull-up to 3V3 handles A3144 OUT; INPUT avoids dual pull-ups
  pinMode(PIN_HALL, INPUT);

  // 3. Start USB-CDC Serial (wait up to 2 s for Serial Monitor on PC)
  Serial.begin(115200);
  uint32_t t0 = millis();
  while (!Serial && (millis() - t0 < 2000)) {
    delay(10);
  }

  // 4. Attach A3144 falling-edge interrupt
  isrLastHallUs = micros();
  attachInterrupt(digitalPinToInterrupt(PIN_HALL), onHallFalling, FALLING);

  Serial.println("\n==================================================");
  Serial.println("  Cat Food Dispenser v2 — Bench Test Firmware");
  Serial.println("  XIAO ESP32C3 + IRLU7843 + A3144 + SW2 Trigger");
  Serial.println("==================================================");
  printStatus();
}

// ===================== MAIN LOOP ==========================================
void loop() {
  uint32_t nowMs = millis();

  // --- 1. Poll & debounce SW2 Microswitch (D1 -> GND) ---
  bool rawBtn = digitalRead(PIN_BTN);
  if (rawBtn != btnRawLast) {
    btnRawLast      = rawBtn;
    btnLastChangeMs = nowMs;
  }
  if ((nowMs - btnLastChangeMs) >= BTN_DEBOUNCE_MS && rawBtn != btnStableState) {
    btnStableState = rawBtn;
    if (btnStableState == LOW) {
      Serial.println("[BTN]  Microswitch pressed!");
      startFeedRound();
    }
  }

  // --- 2. Monitor active feed round ---
  if (feedingActive) {
    noInterrupts();
    uint32_t pulses = isrFeedPulses;
    interrupts();

    if (pulses != lastReportedPulse) {
      lastReportedPulse = pulses;
      Serial.printf("[FEED] Hall pulse %lu/%lu (t=%lu ms)\n",
                    (unsigned long)pulses,
                    (unsigned long)PULSES_PER_ROUND,
                    (unsigned long)(nowMs - feedStartMs));
    }

    if (pulses >= PULSES_PER_ROUND) {
      stopMotor("round complete");
    } else if ((nowMs - feedStartMs) >= FEED_TIMEOUT_MS) {
      stopMotor("TIMEOUT — check magnets, A3144 5V/wiring, or motor stall!");
    }
  }

  // --- 3. Monitor short jog timer ---
  if (jogActive && (int32_t)(nowMs - jogEndMs) >= 0) {
    stopMotor("jog complete");
  }

  // --- 4. Idle Hall diagnostics (turn 48T gear by hand to verify all 6 magnets!) ---
  if (!feedingActive && isrIdleHallEvent) {
    noInterrupts();
    isrIdleHallEvent = false;
    interrupts();
    Serial.printf("[IDLE] A3144 magnet detected! (t=%lu ms)\n", (unsigned long)nowMs);
  }

  // --- 5. Optional Serial Monitor keyboard commands ---
  while (Serial.available() > 0) {
    char cmd = (char)Serial.read();
    switch (cmd) {
      case 'f': case 'F': startFeedRound(); break;
      case 'j': case 'J': startJog();       break;
      case 's': case 'S': stopMotor("serial stop"); break;
      case 'h': case 'H': case '?': printStatus();  break;
      default: break;
    }
  }
}
