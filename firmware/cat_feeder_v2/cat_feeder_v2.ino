/*
 * Outdoor 1-Week Automatic Cat Food Dispenser (v2) — Production Firmware
 * ======================================================================
 * Board: Seeed Studio XIAO ESP32C3
 *        FQBN: esp32:esp32:XIAO_ESP32C3 (USB CDC On Boot = Enabled)
 *        Uses built-in ESP32 Arduino BLE & Preferences (zero extra libraries!)
 *
 * Pin Map (Zero Strapping-Pin Conflicts):
 *   - D1 (GPIO3, RTC)      : SW2 Microswitch (NO -> D1, COM -> GND, INPUT_PULLUP)
 *                            Deep-sleep wakeup! Short press = feed; Hold >= 3s = BLE (5 min)
 *   - D2 (GPIO4, ADC1_CH4) : 2S Battery Voltage Divider
 *                            R4 = 300 kOhm (VBAT -> D2), R5 = 100 kOhm (D2 -> GND),
 *                            C2 = 0.1 uF (D2 -> GND). Nominal ratio = 4.000:1
 *   - D3 (GPIO5)           : IRLU7843 N-MOSFET Gate via R1 (220 Ohm) + R2 (10 kOhm -> GND)
 *                            + Mandatory flyback diode D2 (1N5819/1N4007) across motor!
 *   - D4 (GPIO6)           : Bare TO-92 A3144 Hall Sensor OUT
 *                            (VCC -> 5.0V, GND -> GND, OUT -> D4 + R3 10 kOhm pull-up to 3V3)
 *
 * Features:
 *   1. Hold SW2 >= 3.0 s -> 2x 25 ms motor micro-chirps -> BLE config mode for 5 minutes.
 *   2. Android Chrome Web Bluetooth PWA (app/index.html) configures:
 *        - Single feed size (rotations / Hall pulses: 6 pulses = 1 full turn = 5 pockets)
 *        - Feeding interval (every X hours / Y minutes)
 *        - Motor PWM speed & stall timeout
 *        - Live 2S Li-Ion battery % + voltage + multimeter calibration (saved in NVS)
 *        - Manual Feed Now / Stop / Reset Schedule / Sleep Now
 *   3. 1.0 s stall watchdog (calibrated for 0.9 s/rev = 150 ms/pulse) + 2-stage
 *      pulsed vibration/impact unclogging + safe retry backoff (15m -> 30m -> 60m).
 *   4. Deep sleep between scheduled feeds with RTC-preserved schedule & fault state.
 */

#include <Arduino.h>
#include <Preferences.h>
#include <BLEDevice.h>
#include <BLEServer.h>
#include <BLEUtils.h>
#include <esp_sleep.h>
#include <driver/gpio.h>
#include <sys/time.h>

// ===================== PIN DEFINITIONS (XIAO ESP32C3) =====================
#ifndef D1
  #define D1 3   // GPIO3 (RTC wakeup capable)
#endif
#ifndef D2
  #define D2 4   // GPIO4 (ADC1_CH4 — non-strapping)
#endif
#ifndef D3
  #define D3 5   // GPIO5 (IRLU7843 Gate)
#endif
#ifndef D4
  #define D4 6   // GPIO6 (A3144 Hall OUT)
#endif
#ifndef D7
  #define D7 20  // GPIO20 (Optional switched A3144 Hall VCC — cuts 4 mA sleep draw!)
#endif

constexpr uint8_t PIN_BTN      = D1;
constexpr uint8_t PIN_VBAT     = D2;
constexpr uint8_t PIN_MOTOR    = D3;
constexpr uint8_t PIN_HALL     = D4;
constexpr uint8_t PIN_HALL_PWR = D7;

// ===================== CONSTANTS & TIMING =================================
constexpr uint32_t BLE_HOLD_MS          = 3000;      // Hold SW2 3 s to enable BLE
constexpr uint32_t BLE_WINDOW_MS        = 300000UL;  // 5 minutes BLE awake timeout
constexpr uint32_t BTN_DEBOUNCE_MS      = 40;
constexpr uint32_t HALL_FALL_DEBOUNCE_MS = 35;       // Safe for 0.9 s/rev (~150 ms/pulse)
constexpr uint32_t HALL_EDGE_DEBOUNCE_MS = 20;       // Any-edge motion watchdog debounce
constexpr float    DEFAULT_VBAT_RATIO   = 4.000f;    // 300 kOhm / 100 kOhm divider
constexpr uint32_t RTC_MAGIC_VALUE      = 0xCAFE2026UL;
constexpr uint8_t  MAX_UNCLOG_EPISODES  = 2;
constexpr uint8_t  MAX_JAM_RETRIES      = 3;
constexpr uint32_t JAM_RETRY_SECS[MAX_JAM_RETRIES] = { 15 * 60, 30 * 60, 60 * 60 };

// ===================== BLE UUIDs ==========================================
static const char* BLE_DEVICE_NAME   = "CatFeeder-v2";
static const char* SVC_FEEDER_UUID   = "4fafc201-1fb5-459e-8fcc-c5c9c331914b";
static const char* CHR_CONFIG_UUID   = "beb5483e-36e1-4688-b7f5-ea07361b26a8";
static const char* CHR_STATUS_UUID   = "beb5483e-36e1-4688-b7f5-ea07361b26a9";
static const char* CHR_CMD_UUID      = "beb5483e-36e1-4688-b7f5-ea07361b26aa";
static const uint16_t SVC_BATTERY_16 = 0x180F;
static const uint16_t CHR_BATT_16    = 0x2A19;

// ===================== ENUMS & STRUCTS ====================================
enum FeedResult : uint8_t {
  RES_NONE = 0,
  RES_OK,
  RES_UNCLOGGED,
  RES_JAM_RETRY,
  RES_JAMMED,
  RES_ABORTED
};

enum FeederState : uint8_t {
  ST_IDLE = 0,
  ST_BLE_CONFIG,
  ST_FEEDING,
  ST_UNCLOGGING,
  ST_JAMMED
};

struct FeederConfig {
  uint8_t  pulsesPerFeed = 6;       // 6 Hall pulses = 1 full 360 deg turn = 5 pockets
  uint32_t intervalMin   = 480;     // Default: every 8 hours (480 min)
  uint8_t  motorPwm      = 255;     // 120..255 (255 = full battery torque)
  uint16_t stallMs       = 1000;    // 1.0 s stall watchdog
  float    vbatCal       = DEFAULT_VBAT_RATIO;
  uint32_t totalFeeds    = 0;
};

// ===================== RTC PERSISTENT STATE (SURVIVES DEEP SLEEP) =========
RTC_DATA_ATTR uint32_t rtcMagic            = 0;
RTC_DATA_ATTR int64_t  rtcNextFeedEpochSec = 0;
RTC_DATA_ATTR uint8_t  rtcJamRetries       = 0;
RTC_DATA_ATTR uint8_t  rtcLastResult       = RES_NONE;
RTC_DATA_ATTR uint8_t  rtcLastUnclogs      = 0;

// ===================== GLOBALS ============================================
Preferences  prefs;
FeederConfig cfg;
FeederState  curState = ST_IDLE;

// Hall ISR state
volatile bool     isrTrackFeed    = false;
volatile uint32_t isrFeedPulses   = 0;
volatile uint32_t isrLastFallUs   = 0;
volatile uint32_t isrLastEdgeUs   = 0;
volatile uint32_t isrLastMotionMs = 0;

// Runtime flags (set from BLE callbacks, processed cleanly in main loop)
volatile bool     bleClientConnected = false;
volatile bool     reqFeedNow         = false;
volatile bool     reqStopNow         = false;
volatile bool     reqSleepNow        = false;
volatile bool     reqResetTimer      = false;
volatile bool     reqConfigSave      = false;
volatile int32_t  reqCalibrateMv     = 0;

volatile bool bleActive = false;
uint32_t bleDeadlineMs  = 0;
uint32_t lastTelemMs    = 0;
bool     motorIsOn      = false;

// Last idle battery measurement (never updated while motor is running!)
uint16_t lastBatMv  = 0;
uint16_t lastAdcMv  = 0;
uint8_t  lastBatPct = 0;

// BLE pointers
BLEServer*         pServer      = nullptr;
BLECharacteristic* pCharConfig  = nullptr;
BLECharacteristic* pCharStatus  = nullptr;
BLECharacteristic* pCharCmd     = nullptr;
BLECharacteristic* pCharBattLvl = nullptr;

// Button debounce while awake in BLE mode
bool     btnRawLast     = HIGH;
bool     btnStable      = HIGH;
uint32_t btnChangeMs    = 0;

// Forward declarations
void pushTelemetry(bool notifyBle);
void updateConfigCharacteristic();
void enterDeepSleep();
bool runFeedRound(bool isScheduled);

// ===================== TIME HELPERS (RTC-BACKED) ==========================
int64_t nowEpochSec() {
  struct timeval tv;
  gettimeofday(&tv, nullptr);
  return (int64_t)tv.tv_sec;
}

int64_t secondsToNextFeed() {
  int64_t rem = rtcNextFeedEpochSec - nowEpochSec();
  return rem > 0 ? rem : 0;
}

const char* resultToStr(uint8_t r) {
  switch (r) {
    case RES_OK:        return "OK";
    case RES_UNCLOGGED: return "UNCLOGGED";
    case RES_JAM_RETRY: return "JAM_RETRY";
    case RES_JAMMED:    return "JAMMED";
    case RES_ABORTED:   return "ABORTED";
    default:            return "NONE";
  }
}

const char* stateToStr(FeederState s) {
  switch (s) {
    case ST_BLE_CONFIG: return "BLE_CONFIG";
    case ST_FEEDING:    return "FEEDING";
    case ST_UNCLOGGING: return "UNCLOGGING";
    case ST_JAMMED:     return "JAMMED";
    default:            return "IDLE";
  }
}

// ===================== MOTOR CONTROL ======================================
void setMotorRaw(bool on, uint8_t duty) {
  motorIsOn = on;
  if (!on || duty == 0) {
    // Always cleanly stop LEDC/GPIO LOW
    if (cfg.motorPwm < 255) {
      analogWrite(PIN_MOTOR, 0);
    }
    digitalWrite(PIN_MOTOR, LOW);
    return;
  }
  if (duty >= 255) {
    digitalWrite(PIN_MOTOR, HIGH);
  } else {
    analogWrite(PIN_MOTOR, duty);
  }
}

void setMotor(bool on) {
  setMotorRaw(on, on ? cfg.motorPwm : 0);
}

// 2x 25 ms tactile/audible micro-chirps to confirm 3-second BLE activation
void playBleConfirmChirp() {
  for (int i = 0; i < 2; i++) {
    setMotorRaw(true, 255);
    delay(25);
    setMotorRaw(false, 0);
    if (i == 0) delay(90);
  }
}

// ===================== HALL SENSOR ISR (A3144 ON D4) ======================
void IRAM_ATTR onHallChange() {
  uint32_t nowUs = micros();
  // Any edge (FALLING or RISING) resets the 1.0 s stall watchdog!
  if ((uint32_t)(nowUs - isrLastEdgeUs) >= (HALL_EDGE_DEBOUNCE_MS * 1000UL)) {
    isrLastEdgeUs   = nowUs;
    isrLastMotionMs = millis();
  }
  // Strictly count debounced FALLING edges (magnet arrives -> LOW) for portion dosing
  if (digitalRead(PIN_HALL) == LOW) {
    if ((uint32_t)(nowUs - isrLastFallUs) >= (HALL_FALL_DEBOUNCE_MS * 1000UL)) {
      isrLastFallUs = nowUs;
      if (isrTrackFeed) {
        isrFeedPulses = isrFeedPulses + 1;
      }
    }
  }
}

// ===================== 2S LI-ION BATTERY MEASUREMENT ======================
uint8_t voltageMvTo2SPct(uint16_t mv) {
  // 11-point resting voltage curve for 2S 18650 Li-Ion pack (6.40 V .. 8.40 V)
  static const uint16_t kMv[11]  = { 6400, 6900, 7200, 7360, 7480, 7600, 7740, 7900, 8040, 8200, 8400 };
  static const uint8_t  kPct[11] = {    0,   10,   20,   30,   40,   50,   60,   70,   80,   90,  100 };

  if (mv <= kMv[0])  return 0;
  if (mv >= kMv[10]) return 100;
  for (int i = 0; i < 10; i++) {
    if (mv >= kMv[i] && mv <= kMv[i + 1]) {
      uint32_t span = kMv[i + 1] - kMv[i];
      uint32_t pos  = mv - kMv[i];
      return (uint8_t)(kPct[i] + (pos * 10 + span / 2) / span);
    }
  }
  return 0;
}

void sampleBatteryIdle() {
  if (motorIsOn) return;  // Never sample under motor load sag!

  // Discard 4 warm-up reads, average 32 factory-calibrated mV samples
  for (int i = 0; i < 4; i++) {
    (void)analogReadMilliVolts(PIN_VBAT);
    delayMicroseconds(300);
  }
  uint32_t sumMv = 0;
  constexpr int kSamples = 32;
  for (int i = 0; i < kSamples; i++) {
    sumMv += analogReadMilliVolts(PIN_VBAT);
    delayMicroseconds(500);
  }
  uint16_t avgAdc = (uint16_t)((sumMv + kSamples / 2) / kSamples);
  lastAdcMv  = avgAdc;
  lastBatMv  = (uint16_t)lroundf((float)avgAdc * cfg.vbatCal);
  lastBatPct = voltageMvTo2SPct(lastBatMv);
}

// ===================== NVS CONFIG STORAGE =================================
void loadConfig() {
  prefs.begin("feeder", true);
  cfg.pulsesPerFeed = constrain((int)prefs.getUChar("pulses", 6), 1, 60);
  cfg.intervalMin   = constrain((long)prefs.getUInt("int_min", 480), 1L, 10080L);
  cfg.motorPwm      = constrain((int)prefs.getUChar("pwm", 255), 120, 255);
  cfg.stallMs       = constrain((int)prefs.getUShort("stall_ms", 1000), 400, 5000);
  cfg.vbatCal       = prefs.getFloat("vbat_cal", DEFAULT_VBAT_RATIO);
  if (isnan(cfg.vbatCal) || cfg.vbatCal < 1.5f || cfg.vbatCal > 10.0f) {
    cfg.vbatCal = DEFAULT_VBAT_RATIO;
  }
  cfg.totalFeeds    = prefs.getUInt("feeds", 0);
  prefs.end();
}

void saveConfig() {
  prefs.begin("feeder", false);
  prefs.putUChar("pulses", cfg.pulsesPerFeed);
  prefs.putUInt("int_min", cfg.intervalMin);
  prefs.putUChar("pwm", cfg.motorPwm);
  prefs.putUShort("stall_ms", cfg.stallMs);
  prefs.putFloat("vbat_cal", cfg.vbatCal);
  prefs.putUInt("feeds", cfg.totalFeeds);
  prefs.end();
}

// Tiny zero-dependency JSON field parsers (avoids external ArduinoJson dependency)
bool parseJsonInt(const String& s, const char* key, long& outVal) {
  String pat = String("\"") + key + "\"";
  int idx = s.indexOf(pat);
  if (idx < 0) return false;
  int colon = s.indexOf(':', idx + pat.length());
  if (colon < 0) return false;
  int p = colon + 1;
  while (p < (int)s.length() && (s[p] == ' ' || s[p] == '\t')) p++;
  if (p >= (int)s.length()) return false;
  char* endPtr = nullptr;
  long v = strtol(s.c_str() + p, &endPtr, 10);
  if (endPtr == s.c_str() + p) return false;
  outVal = v;
  return true;
}

// ===================== BLE CALLBACKS ======================================
class FeederServerCB : public BLEServerCallbacks {
  void onConnect(BLEServer* srv) override {
    bleClientConnected = true;
    bleDeadlineMs = millis() + BLE_WINDOW_MS;
    Serial.println("[BLE]  Phone connected.");
  }
  void onDisconnect(BLEServer* srv) override {
    bleClientConnected = false;
    Serial.println("[BLE]  Phone disconnected; resuming advertising.");
    if (bleActive) {
      BLEDevice::startAdvertising();
    }
  }
};

class ConfigCharCB : public BLECharacteristicCallbacks {
  void onWrite(BLECharacteristic* pChar) override {
    String val = pChar->getValue();
    bleDeadlineMs = millis() + BLE_WINDOW_MS;
    Serial.printf("[BLE]  Config write: %s\n", val.c_str());

    long v = 0;
    bool changed = false;
    bool intervalChanged = false;

    if (parseJsonInt(val, "pulses", v)) {
      cfg.pulsesPerFeed = (uint8_t)constrain(v, 1L, 60L);
      changed = true;
    }
    if (parseJsonInt(val, "interval_min", v)) {
      uint32_t newInt = (uint32_t)constrain(v, 1L, 10080L);
      if (newInt != cfg.intervalMin) {
        cfg.intervalMin = newInt;
        intervalChanged = true;
      }
      changed = true;
    }
    if (parseJsonInt(val, "pwm", v)) {
      cfg.motorPwm = (uint8_t)constrain(v, 120L, 255L);
      changed = true;
    }
    if (parseJsonInt(val, "stall_ms", v)) {
      cfg.stallMs = (uint16_t)constrain(v, 400L, 5000L);
      changed = true;
    }

    if (changed) {
      reqConfigSave = true;
      if (intervalChanged) {
        reqResetTimer = true;
      }
    }
  }
};

class CmdCharCB : public BLECharacteristicCallbacks {
  void onWrite(BLECharacteristic* pChar) override {
    String cmd = pChar->getValue();
    cmd.trim();
    bleDeadlineMs = millis() + BLE_WINDOW_MS;
    Serial.printf("[BLE]  Command: %s\n", cmd.c_str());

    if (cmd.equalsIgnoreCase("FEED")) {
      reqFeedNow = true;
    } else if (cmd.equalsIgnoreCase("STOP")) {
      reqStopNow = true;
    } else if (cmd.equalsIgnoreCase("SLEEP")) {
      reqSleepNow = true;
    } else if (cmd.equalsIgnoreCase("RESET_TIMER")) {
      reqResetTimer = true;
    } else if (cmd.startsWith("CAL:") || cmd.startsWith("cal:")) {
      long mv = cmd.substring(4).toInt();
      if (mv >= 4000 && mv <= 10000) {
        reqCalibrateMv = (int32_t)mv;
      }
    }
  }
};

void updateConfigCharacteristic() {
  if (!bleActive || !pCharConfig) return;
  char buf[128];
  snprintf(buf, sizeof(buf),
           "{\"pulses\":%u,\"interval_min\":%lu,\"pwm\":%u,\"stall_ms\":%u}",
           cfg.pulsesPerFeed, (unsigned long)cfg.intervalMin, cfg.motorPwm, cfg.stallMs);
  pCharConfig->setValue(buf);
}

void pushTelemetry(bool notifyBle) {
  sampleBatteryIdle();
  uint32_t bleRemSec = 0;
  if (bleActive && (int32_t)(bleDeadlineMs - millis()) > 0) {
    bleRemSec = (bleDeadlineMs - millis()) / 1000UL;
  }

  char buf[240];
  snprintf(buf, sizeof(buf),
           "{\"bat_pct\":%u,\"bat_mv\":%u,\"adc_mv\":%u,\"cal\":%.4f,"
           "\"state\":\"%s\",\"ble_sec\":%lu,\"next_sec\":%lld,"
           "\"last\":\"%s\",\"unclogs\":%u,\"retries\":%u,\"feeds\":%lu}",
           lastBatPct, lastBatMv, lastAdcMv, cfg.vbatCal,
           stateToStr(curState),
           (unsigned long)bleRemSec,
           (long long)secondsToNextFeed(),
           resultToStr(rtcLastResult),
           rtcLastUnclogs,
           rtcJamRetries,
           (unsigned long)cfg.totalFeeds);

  if (bleActive && pCharStatus && pCharBattLvl) {
    pCharStatus->setValue(buf);
    pCharBattLvl->setValue(&lastBatPct, 1);
    if (notifyBle && bleClientConnected) {
      pCharStatus->notify();
      pCharBattLvl->notify();
    }
  }
}

void startBleConfigMode() {
  if (bleActive) {
    bleDeadlineMs = millis() + BLE_WINDOW_MS;
    return;
  }
  Serial.println("[BLE]  Starting Bluetooth config mode (5 minutes)...");
  curState      = ST_BLE_CONFIG;
  bleActive     = true;
  bleDeadlineMs = millis() + BLE_WINDOW_MS;

  BLEDevice::init(BLE_DEVICE_NAME);
  pServer = BLEDevice::createServer();
  pServer->setCallbacks(new FeederServerCB());

  // Custom CatFeeder Service
  BLEService* pSvc = pServer->createService(SVC_FEEDER_UUID);
  pCharConfig = pSvc->createCharacteristic(
      CHR_CONFIG_UUID, BLECharacteristic::PROPERTY_READ | BLECharacteristic::PROPERTY_WRITE);
  pCharConfig->setCallbacks(new ConfigCharCB());

  pCharStatus = pSvc->createCharacteristic(
      CHR_STATUS_UUID, BLECharacteristic::PROPERTY_READ | BLECharacteristic::PROPERTY_NOTIFY);

  pCharCmd = pSvc->createCharacteristic(
      CHR_CMD_UUID, BLECharacteristic::PROPERTY_WRITE | BLECharacteristic::PROPERTY_WRITE_NR);
  pCharCmd->setCallbacks(new CmdCharCB());
  pSvc->start();

  // Standard Battery Service (0x180F / 0x2A19)
  BLEService* pBattSvc = pServer->createService(BLEUUID(SVC_BATTERY_16));
  pCharBattLvl = pBattSvc->createCharacteristic(
      BLEUUID(CHR_BATT_16), BLECharacteristic::PROPERTY_READ | BLECharacteristic::PROPERTY_NOTIFY);
  pBattSvc->start();

  updateConfigCharacteristic();
  pushTelemetry(false);

  BLEAdvertising* pAdv = BLEDevice::getAdvertising();
  pAdv->addServiceUUID(SVC_FEEDER_UUID);
  pAdv->addServiceUUID(BLEUUID(SVC_BATTERY_16));
  pAdv->setScanResponse(true);
  pAdv->setMinPreferred(0x06);
  BLEDevice::startAdvertising();
  Serial.printf("[BLE]  Advertising as \"%s\".\n", BLE_DEVICE_NAME);
}

void stopBleForSleep() {
  if (!bleActive) return;
  Serial.println("[BLE]  Stopping advertising & disconnecting client before sleep...");
  bleActive = false;
  curState  = ST_IDLE;

  // Stop advertising first so onDisconnect does NOT restart advertising!
  BLEAdvertising* pAdv = BLEDevice::getAdvertising();
  if (pAdv != nullptr) {
    pAdv->stop();
  }
  // Gently disconnect any connected phone so the app sees a clean disconnect
  if (pServer != nullptr && bleClientConnected) {
    pServer->disconnect(pServer->getConnId());
    uint32_t t0 = millis();
    while (bleClientConnected && (millis() - t0 < 400)) {
      delay(10);
    }
  }
  // NOTE: Do NOT call BLEDevice::deinit() right before esp_deep_sleep_start()!
  // On Arduino-ESP32 3.x / NimBLE, deinit() during client teardown can panic-reboot
  // into a cold boot (re-enabling BLE!). Deep sleep powers down the BT radio in hardware.
  delay(80);
}

// ===================== 2-STAGE VIBRATION UNCLOGGING =======================
// Wait in 5 ms slices while watching for Hall motion or manual STOP abort.
// Returns: +1 if Hall motion detected (unclogged!), -1 if aborted, 0 if timed out.
int waitSliceWatchMotion(uint32_t durationMs, uint32_t motionBaselineMs) {
  uint32_t t0 = millis();
  while ((millis() - t0) < durationMs) {
    if (reqStopNow) return -1;
    // Allow physical microswitch emergency stop while unclogging
    if (digitalRead(PIN_BTN) == LOW) {
      delay(30);
      if (digitalRead(PIN_BTN) == LOW) {
        reqStopNow = true;
        return -1;
      }
    }
    noInterrupts();
    uint32_t m = isrLastMotionMs;
    interrupts();
    if (m != motionBaselineMs) {
      return 1;  // Rotor broke free!
    }
    delay(5);
  }
  return 0;
}

bool attemptVibrationUnclog(uint32_t& cumulativeOnMs) {
  curState = ST_UNCLOGGING;
  pushTelemetry(true);

  noInterrupts();
  uint32_t baselineMotion = isrLastMotionMs;
  interrupts();

  // Relax pause (200 ms) so TPU 95A comb fingers recoil slightly
  setMotor(false);
  int r = waitSliceWatchMotion(200, baselineMotion);
  if (r != 0) return (r > 0);

  // STAGE 1: Rapid vibration chatter (~9 Hz: 10x [50 ms full ON / 60 ms OFF])
  Serial.println("[ANTI-JAM] Stage 1: High-frequency vibration (50ms ON / 60ms OFF)...");
  for (int i = 0; i < 10; i++) {
    setMotorRaw(true, 255);
    cumulativeOnMs += 50;
    r = waitSliceWatchMotion(50, baselineMotion);
    setMotorRaw(false, 0);
    if (r != 0) {
      if (r > 0) Serial.printf("[ANTI-JAM] Cleared on Stage 1 pulse #%d!\n", i + 1);
      return (r > 0);
    }
    r = waitSliceWatchMotion(60, baselineMotion);
    if (r != 0) {
      if (r > 0) Serial.printf("[ANTI-JAM] Cleared during Stage 1 recoil #%d!\n", i + 1);
      return (r > 0);
    }
  }

  // Thermal cooldown between Stage 1 & Stage 2
  Serial.println("[ANTI-JAM] Cooldown 600 ms before Stage 2...");
  r = waitSliceWatchMotion(600, baselineMotion);
  if (r != 0) return (r > 0);

  // STAGE 2: Heavy impact-hammer bursts (~4 Hz: 6x [120 ms full ON / 120 ms OFF])
  Serial.println("[ANTI-JAM] Stage 2: Impact-hammer pulses (120ms ON / 120ms OFF)...");
  for (int i = 0; i < 6; i++) {
    setMotorRaw(true, 255);
    cumulativeOnMs += 120;
    r = waitSliceWatchMotion(120, baselineMotion);
    setMotorRaw(false, 0);
    if (r != 0) {
      if (r > 0) Serial.printf("[ANTI-JAM] Cleared on Stage 2 impact #%d!\n", i + 1);
      return (r > 0);
    }
    r = waitSliceWatchMotion(120, baselineMotion);
    if (r != 0) {
      if (r > 0) Serial.printf("[ANTI-JAM] Cleared during Stage 2 recoil #%d!\n", i + 1);
      return (r > 0);
    }
  }

  Serial.println("[ANTI-JAM] Rotor still stuck after Stage 1 + Stage 2.");
  return false;
}

// ===================== FEED EXECUTION WITH 1s STALL GUARD =================
bool runFeedRound(bool isScheduled) {
  reqFeedNow = false;
  reqStopNow = false;

  Serial.printf("\n[FEED] Starting %s feed: target=%u pulses, PWM=%u, stall=%u ms\n",
                isScheduled ? "SCHEDULED" : "MANUAL",
                cfg.pulsesPerFeed, cfg.motorPwm, cfg.stallMs);

  // Wait briefly if button is still physically held down so it doesn't self-abort
  while (digitalRead(PIN_BTN) == LOW) {
    delay(10);
  }
  delay(30);

  curState = ST_FEEDING;
  pushTelemetry(true);

  uint32_t nowMs = millis();
  noInterrupts();
  isrFeedPulses   = 0;
  isrLastFallUs   = micros();  // Blank turn-on EMI spike for HALL_FALL_DEBOUNCE_MS
  isrLastEdgeUs   = micros();
  isrLastMotionMs = nowMs;
  isrTrackFeed    = true;
  interrupts();

  uint32_t feedStartMs      = nowMs;
  uint32_t lastReported     = 0;
  uint8_t  unclogEpisodes   = 0;
  uint32_t cumulativeOnMs   = 0;
  uint32_t lastLoopMs       = nowMs;
  const uint32_t maxOnMs    = max(15000UL, (unsigned long)cfg.pulsesPerFeed * 1200UL);

  setMotor(true);

  bool success = false;
  bool aborted = false;

  while (true) {
    nowMs = millis();
    uint32_t dt = nowMs - lastLoopMs;
    lastLoopMs = nowMs;
    if (motorIsOn) cumulativeOnMs += dt;

    // 1. Check manual abort (BLE STOP or physical SW2 press)
    if (reqStopNow) {
      aborted = true;
      break;
    }
    if (digitalRead(PIN_BTN) == LOW) {
      delay(30);
      if (digitalRead(PIN_BTN) == LOW) {
        aborted = true;
        break;
      }
    }

    // 2. Read Hall progress atomically
    noInterrupts();
    uint32_t pulses     = isrFeedPulses;
    uint32_t lastMotion = isrLastMotionMs;
    interrupts();

    if (pulses != lastReported) {
      lastReported = pulses;
      Serial.printf("[FEED] Pulse %lu/%u (t=%lu ms)\n",
                    (unsigned long)pulses, cfg.pulsesPerFeed,
                    (unsigned long)(nowMs - feedStartMs));
    }

    // 3. Target reached?
    if (pulses >= cfg.pulsesPerFeed) {
      success = true;
      break;
    }

    // 4. Hard cumulative motor-ON thermal safety limit
    if (cumulativeOnMs >= maxOnMs) {
      Serial.printf("[FEED] Hard thermal ON-time limit reached (%lu ms)!\n", (unsigned long)cumulativeOnMs);
      break;
    }

    // 5. 1-second Stall Watchdog -> Trigger Smart Vibration Unclogging!
    if ((nowMs - lastMotion) >= cfg.stallMs) {
      setMotor(false);
      Serial.printf("[FEED] STALL detected (%u ms without Hall edge)!\n", cfg.stallMs);

      if (unclogEpisodes >= MAX_UNCLOG_EPISODES) {
        Serial.println("[FEED] Max unclog episodes reached — stopping safely.");
        break;
      }

      unclogEpisodes++;
      bool freed = attemptVibrationUnclog(cumulativeOnMs);
      if (reqStopNow) {
        aborted = true;
        break;
      }
      if (!freed) {
        break;  // Hard jam
      }

      // Rotor freed! Resume normal feeding with fresh watchdog timer
      curState = ST_FEEDING;
      pushTelemetry(true);
      noInterrupts();
      isrLastMotionMs = millis();
      interrupts();
      lastLoopMs = millis();
      setMotor(true);
    }

    delay(5);
  }

  // Always stop motor cleanly
  setMotor(false);
  noInterrupts();
  isrTrackFeed = false;
  uint32_t finalPulses = isrFeedPulses;
  interrupts();

  rtcLastUnclogs = unclogEpisodes;

  if (success) {
    rtcJamRetries = 0;
    rtcLastResult = (unclogEpisodes > 0) ? RES_UNCLOGGED : RES_OK;
    cfg.totalFeeds++;
    saveConfig();
    if (isScheduled) {
      rtcNextFeedEpochSec = nowEpochSec() + (int64_t)cfg.intervalMin * 60LL;
    }
    Serial.printf("[FEED] SUCCESS! %lu/%u pulses in %lu ms (unclogs=%u, total=%lu).\n",
                  (unsigned long)finalPulses, cfg.pulsesPerFeed,
                  (unsigned long)(millis() - feedStartMs), unclogEpisodes,
                  (unsigned long)cfg.totalFeeds);
    curState = bleActive ? ST_BLE_CONFIG : ST_IDLE;
  } else if (aborted) {
    rtcLastResult = RES_ABORTED;
    Serial.println("[FEED] Aborted by user.");
    curState = bleActive ? ST_BLE_CONFIG : ST_IDLE;
  } else {
    // Hard jam after unclogging attempts -> schedule smart backoff retry!
    if (rtcJamRetries < MAX_JAM_RETRIES) {
      uint32_t retrySec = JAM_RETRY_SECS[rtcJamRetries];
      rtcJamRetries++;
      rtcLastResult = RES_JAM_RETRY;
      rtcNextFeedEpochSec = nowEpochSec() + (int64_t)retrySec;
      Serial.printf("[FEED] JAMMED! Motor stopped. Scheduled retry %u/%u in %lu min.\n",
                    rtcJamRetries, MAX_JAM_RETRIES, (unsigned long)(retrySec / 60));
    } else {
      // Exhausted quick retries -> wait until next normal meal interval (don't drain battery)
      rtcJamRetries = 0;
      rtcLastResult = RES_JAMMED;
      rtcNextFeedEpochSec = nowEpochSec() + (int64_t)cfg.intervalMin * 60LL;
      Serial.printf("[FEED] JAMMED after %u retries! Waiting for next scheduled meal (%lu min).\n",
                    MAX_JAM_RETRIES, (unsigned long)cfg.intervalMin);
    }
    curState = ST_JAMMED;
  }

  delay(80);  // Let VBAT recover before sampling idle battery
  pushTelemetry(true);
  return success;
}

// ===================== DEEP SLEEP =========================================
void enterDeepSleep() {
  setMotor(false);
  stopBleForSleep();

  // Power OFF A3144 Hall sensor (if wired to D7) and detach Hall interrupt
  detachInterrupt(digitalPinToInterrupt(PIN_HALL));
  digitalWrite(PIN_HALL_PWR, LOW);

  // Wait until microswitch is released so we don't immediately re-wake
  while (digitalRead(PIN_BTN) == LOW) {
    delay(20);
  }
  delay(50);

  int64_t sleepSec = secondsToNextFeed();
  if (sleepSec < 5) sleepSec = 5;

  // CRITICAL ESP32-C3 DEEP-SLEEP GPIO FIX:
  // Internal pull-ups disconnect in deep sleep unless explicitly latched with gpio_hold_en()!
  // Without this, D1 (GPIO3) floats LOW and immediately wakes the chip back up.
  gpio_set_direction((gpio_num_t)PIN_BTN, GPIO_MODE_INPUT);
  gpio_pulldown_dis((gpio_num_t)PIN_BTN);
  gpio_pullup_en((gpio_num_t)PIN_BTN);
  gpio_hold_en((gpio_num_t)PIN_BTN);

  // Keep MOSFET gate (D3) & Hall power (D7) firmly LOW during deep sleep
  gpio_hold_en((gpio_num_t)PIN_MOTOR);
  gpio_hold_en((gpio_num_t)PIN_HALL_PWR);
  gpio_deep_sleep_hold_en();

  // Enable GPIO wakeup on SW2 (D1 / GPIO3 active-LOW) & timer wakeup
  uint64_t mask = (1ULL << PIN_BTN);
  esp_deep_sleep_enable_gpio_wakeup(mask, ESP_GPIO_WAKEUP_GPIO_LOW);
  esp_sleep_enable_timer_wakeup((uint64_t)sleepSec * 1000000ULL);

  Serial.printf("[SLEEP] Entering deep sleep for %lld s (%lld min). Hold SW2 3s anytime for BLE.\n",
                (long long)sleepSec, (long long)(sleepSec / 60));
  Serial.flush();
  delay(60);
  esp_deep_sleep_start();
}

// ===================== CALIBRATION & SERIAL HELPERS =======================
void applyBatteryCalibration(int32_t measuredMv) {
  sampleBatteryIdle();
  if (lastAdcMv < 200) {
    Serial.printf("[CAL]  Rejected: ADC too low (%u mV) — is 2S battery connected?\n", lastAdcMv);
    return;
  }
  float newFactor = (float)measuredMv / (float)lastAdcMv;
  if (newFactor < 1.5f || newFactor > 10.0f) {
    Serial.printf("[CAL]  Rejected: computed factor %.4f out of range [1.5..10.0]\n", newFactor);
    return;
  }
  cfg.vbatCal = newFactor;
  saveConfig();
  sampleBatteryIdle();
  Serial.printf("[CAL]  Calibrated! measured=%ld mV, adc=%u mV -> factor=%.4f (now %u mV / %u%%)\n",
                (long)measuredMv, lastAdcMv, cfg.vbatCal, lastBatMv, lastBatPct);
  pushTelemetry(true);
}

void printSerialStatus() {
  sampleBatteryIdle();
  Serial.println("==================================================");
  Serial.printf("State: %s | BLE: %s | Last: %s (unclogs=%u, retries=%u)\n",
                stateToStr(curState), bleActive ? "ON" : "OFF",
                resultToStr(rtcLastResult), rtcLastUnclogs, rtcJamRetries);
  Serial.printf("Battery: %u%% (%.2f V, raw ADC=%u mV, cal=%.4f)\n",
                lastBatPct, lastBatMv / 1000.0f, lastAdcMv, cfg.vbatCal);
  Serial.printf("Config: pulses=%u, interval=%lu min, pwm=%u, stall=%u ms, totalFeeds=%lu\n",
                cfg.pulsesPerFeed, (unsigned long)cfg.intervalMin,
                cfg.motorPwm, cfg.stallMs, (unsigned long)cfg.totalFeeds);
  Serial.printf("Next feed in: %lld s | SW2=%s | A3144(D4)=%s\n",
                (long long)secondsToNextFeed(),
                digitalRead(PIN_BTN) == LOW ? "PRESSED" : "RELEASED",
                digitalRead(PIN_HALL) == LOW ? "MAGNET(LOW)" : "NONE(HIGH)");
  Serial.println("Serial cmds: [f] feed | [b] BLE 5m | [s] stop | [h] status | [c 7850] cal mV | [z] sleep");
  Serial.println("==================================================");
}

// ===================== SETUP (WAKE ROUTER) ================================
void setup() {
  // 0. Release any deep-sleep GPIO pad holds from previous sleep cycle!
  gpio_deep_sleep_hold_dis();
  gpio_hold_dis((gpio_num_t)PIN_BTN);
  gpio_hold_dis((gpio_num_t)PIN_MOTOR);
  gpio_hold_dis((gpio_num_t)PIN_HALL_PWR);

  // 1. Force motor MOSFET OFF immediately on every boot/wake!
  pinMode(PIN_MOTOR, OUTPUT);
  digitalWrite(PIN_MOTOR, LOW);

  // 2. Power ON A3144 Hall sensor (if wired to D7) and configure inputs & ADC
  pinMode(PIN_HALL_PWR, OUTPUT);
  digitalWrite(PIN_HALL_PWR, HIGH);
  pinMode(PIN_BTN, INPUT_PULLUP);
  pinMode(PIN_HALL, INPUT);  // External 10 kOhm pull-up on D4
  analogReadResolution(12);
  analogSetPinAttenuation(PIN_VBAT, ADC_11db);
  delay(5);  // Allow A3144 power rail to settle before attaching interrupt

  // 3. Load persistent NVS settings
  loadConfig();

  // 4. Attach A3144 CHANGE interrupt
  attachInterrupt(digitalPinToInterrupt(PIN_HALL), onHallChange, CHANGE);

  // 5. Inspect wakeup cause BEFORE blocking on Serial (for snappy 3s button timing!)
  esp_sleep_wakeup_cause_t wakeCause = esp_sleep_get_wakeup_cause();
  bool isColdBoot = (rtcMagic != RTC_MAGIC_VALUE) || (wakeCause == ESP_SLEEP_WAKEUP_UNDEFINED);

  // If woken by SW2 button press from deep sleep, measure hold duration immediately!
  bool startBleFromHold = false;
  bool runShortPressFeed = false;

  if (!isColdBoot && wakeCause == ESP_SLEEP_WAKEUP_GPIO) {
    uint32_t tHoldStart = millis();
    bool confirmedBle = false;
    while (digitalRead(PIN_BTN) == LOW) {
      if ((millis() - tHoldStart) >= BLE_HOLD_MS) {
        confirmedBle = true;
        playBleConfirmChirp();
        break;
      }
      delay(10);
    }
    if (confirmedBle) {
      startBleFromHold = true;
    } else if ((millis() - tHoldStart) >= BTN_DEBOUNCE_MS) {
      runShortPressFeed = true;
    } else {
      // Glitch wake (< 40 ms) -> go straight back to sleep
      enterDeepSleep();
    }
  }

  // 6. Start USB-CDC Serial (brief wait only on cold boot / BLE mode)
  Serial.begin(115200);
  if (isColdBoot) {
    uint32_t t0 = millis();
    while (!Serial && (millis() - t0 < 1500)) delay(10);
  }

  // 7. Initialize RTC schedule on cold boot
  if (rtcMagic != RTC_MAGIC_VALUE) {
    rtcMagic            = RTC_MAGIC_VALUE;
    rtcNextFeedEpochSec = nowEpochSec() + (int64_t)cfg.intervalMin * 60LL;
    rtcJamRetries       = 0;
    rtcLastResult       = RES_NONE;
    rtcLastUnclogs      = 0;
  }

  sampleBatteryIdle();

  // 8. Route based on wakeup reason
  if (wakeCause == ESP_SLEEP_WAKEUP_TIMER && !isColdBoot) {
    Serial.println("\n[WAKE] Scheduled timer wakeup!");
    runFeedRound(true);
    enterDeepSleep();
  } else if (runShortPressFeed) {
    Serial.println("\n[WAKE] Short SW2 press -> manual feed!");
    runFeedRound(false);
    enterDeepSleep();
  } else if (startBleFromHold) {
    Serial.println("\n[WAKE] 3-second SW2 hold -> BLE configuration mode!");
    // Wait for button release before starting main loop
    while (digitalRead(PIN_BTN) == LOW) delay(10);
    startBleConfigMode();
    printSerialStatus();
  } else {
    // Cold boot (power-on or USB flash): open 5-minute BLE config window so you can
    // configure immediately or test over USB, then auto-sleep into the schedule!
    Serial.println("\n[BOOT] Cold boot -> opening 5-minute BLE setup window.");
    startBleConfigMode();
    printSerialStatus();
  }
}

// ===================== MAIN LOOP (ACTIVE ONLY DURING BLE WINDOW) ==========
void loop() {
  uint32_t nowMs = millis();

  // 1. Handle deferred BLE config save & timer reset
  if (reqConfigSave) {
    reqConfigSave = false;
    saveConfig();
    updateConfigCharacteristic();
    Serial.printf("[CFG]  Saved: pulses=%u, interval=%lu min, pwm=%u, stall=%u ms\n",
                  cfg.pulsesPerFeed, (unsigned long)cfg.intervalMin, cfg.motorPwm, cfg.stallMs);
    pushTelemetry(true);
  }
  if (reqResetTimer) {
    reqResetTimer = false;
    rtcJamRetries = 0;
    rtcNextFeedEpochSec = nowEpochSec() + (int64_t)cfg.intervalMin * 60LL;
    Serial.printf("[TIME] Schedule reset -> next feed in %lu min.\n", (unsigned long)cfg.intervalMin);
    pushTelemetry(true);
  }
  if (reqCalibrateMv > 0) {
    int32_t mv = reqCalibrateMv;
    reqCalibrateMv = 0;
    applyBatteryCalibration(mv);
  }

  // 2. Handle Feed / Sleep requests from BLE or Serial
  if (reqFeedNow) {
    runFeedRound(false);
    bleDeadlineMs = millis() + BLE_WINDOW_MS;
  }
  if (reqSleepNow) {
    reqSleepNow = false;
    enterDeepSleep();
  }

  // 3. If a scheduled feed falls due while sitting in BLE mode, execute it!
  if (nowEpochSec() >= rtcNextFeedEpochSec) {
    Serial.println("[SCHED] Scheduled meal due while awake!");
    runFeedRound(true);
  }

  // 4. Poll SW2 button while awake in BLE mode:
  //    Short press -> manual feed; Hold >= 3s -> reset 5-min BLE timer + chirp!
  bool rawBtn = digitalRead(PIN_BTN);
  if (rawBtn != btnRawLast) {
    btnRawLast  = rawBtn;
    btnChangeMs = nowMs;
  }
  if ((nowMs - btnChangeMs) >= BTN_DEBOUNCE_MS && rawBtn != btnStable) {
    btnStable = rawBtn;
    if (btnStable == LOW) {
      uint32_t tPress = millis();
      bool longHold = false;
      while (digitalRead(PIN_BTN) == LOW) {
        if ((millis() - tPress) >= BLE_HOLD_MS) {
          longHold = true;
          playBleConfirmChirp();
          bleDeadlineMs = millis() + BLE_WINDOW_MS;
          Serial.println("[BTN]  3s hold -> BLE timer extended to 5 min.");
          pushTelemetry(true);
          while (digitalRead(PIN_BTN) == LOW) delay(10);
          break;
        }
        delay(10);
      }
      btnStable = HIGH;
      btnRawLast = HIGH;
      if (!longHold) {
        Serial.println("[BTN]  Short press -> manual feed round!");
        runFeedRound(false);
        bleDeadlineMs = millis() + BLE_WINDOW_MS;
      }
    }
  }

  // 5. Periodic telemetry notification every 1.5 s while BLE is active
  if ((nowMs - lastTelemMs) >= 1500UL) {
    lastTelemMs = nowMs;
    pushTelemetry(true);
  }

  // 6. Auto-sleep when 5-minute BLE window expires
  if (bleActive && (int32_t)(nowMs - bleDeadlineMs) >= 0) {
    Serial.println("[BLE]  5-minute configuration window expired.");
    enterDeepSleep();
  }

  // 7. Optional USB Serial commands for bench testing
  if (Serial.available() > 0) {
    String line = Serial.readStringUntil('\n');
    line.trim();
    if (line.equalsIgnoreCase("f")) {
      reqFeedNow = true;
    } else if (line.equalsIgnoreCase("b")) {
      bleDeadlineMs = millis() + BLE_WINDOW_MS;
      startBleConfigMode();
    } else if (line.equalsIgnoreCase("s")) {
      reqStopNow = true;
    } else if (line.equalsIgnoreCase("h") || line == "?") {
      printSerialStatus();
    } else if (line.equalsIgnoreCase("z")) {
      reqSleepNow = true;
    } else if (line.startsWith("c ") || line.startsWith("C ")) {
      long mv = line.substring(2).toInt();
      if (mv >= 4000 && mv <= 10000) applyBatteryCalibration((int32_t)mv);
    }
  }

  delay(10);
}
