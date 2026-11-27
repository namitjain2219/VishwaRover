// ===== Extras: camera sync LED, Wi-Fi signal strength, battery voltage =====
#pragma once

// ---------- Camera sync LED ----------
// "L 5" -> blink 5 times. Each time the LED turns ON the ESP32 sends "B,<ms>".
// The laptop finds the blink in the LEFT and RIGHT camera videos: the frame-time
// difference = how far apart the two Wi-Fi cameras are in time (their sync error).
int syncBlinksLeft = 0;
bool syncOn = false;
uint32_t syncNextMs = 0;

void syncStart(int blinks, uint32_t nowMs) {
  syncBlinksLeft = constrain(blinks, 1, 50);
  syncOn = false;
  syncNextMs = nowMs;
}

void syncUpdate(uint32_t nowMs) {
  if (syncBlinksLeft <= 0 || (int32_t)(nowMs - syncNextMs) < 0) return;
  if (!syncOn) {
    digitalWrite(PIN_SYNC_LED, HIGH);
    syncOn = true;
    char msg[24];
    snprintf(msg, sizeof(msg), "B,%lu", (unsigned long)nowMs);
    sendLine(msg);
    syncNextMs = nowMs + SYNC_ON_MS;
  } else {
    digitalWrite(PIN_SYNC_LED, LOW);
    syncOn = false;
    syncBlinksLeft--;
    syncNextMs = nowMs + SYNC_OFF_MS;
  }
}

// ---------- Wi-Fi signal strength ----------
int rssiDbm = 0;                  // 0 = not connected / no Wi-Fi
bool wifiWeak = false;
uint32_t weakSinceMs = 0, lastRssiMs = 0;

void rssiUpdate(uint32_t nowMs) {
#if HAVE_WIFI
  if (nowMs - lastRssiMs < 500) return;
  lastRssiMs = nowMs;
  if (WiFi.status() != WL_CONNECTED) { rssiDbm = 0; wifiWeak = false; weakSinceMs = 0; return; }
  rssiDbm = WiFi.RSSI();
  if (rssiDbm < WEAK_RSSI_DBM) {
    if (!weakSinceMs) weakSinceMs = nowMs;
    wifiWeak = nowMs - weakSinceMs > WEAK_RSSI_MS;
  } else { weakSinceMs = 0; wifiWeak = false; }
#endif
}

// ---------- Battery ----------
float batteryV = -1;              // -1 = not fitted
bool battLow = false, battCritical = false;
uint32_t critSinceMs = 0, lastBattMs = 0;

void batteryUpdate(uint32_t nowMs) {
#if BATTERY_ENABLED
  if (nowMs - lastBattMs < 200) return;
  lastBattMs = nowMs;
  float v = analogReadMilliVolts(PIN_BATTERY) / 1000.0f * BATT_DIVIDER * BATT_CAL;
  batteryV = batteryV < 0 ? v : 0.9f * batteryV + 0.1f * v;      // smooth out motor-current dips
  battLow = batteryV < BATT_LOW_V;
  if (batteryV < BATT_CRITICAL_V) {
    if (!critSinceMs) critSinceMs = nowMs;
    if (nowMs - critSinceMs > 5000) battCritical = true;          // must stay low 5 s
  } else {
    critSinceMs = 0;
    if (batteryV > BATT_CRITICAL_V + 0.2f) battCritical = false;  // small gap so it doesn't flicker
  }
#endif
}

void extrasSetup() {
  pinMode(PIN_SYNC_LED, OUTPUT);
  digitalWrite(PIN_SYNC_LED, LOW);
}

void extrasUpdate(uint32_t nowMs) {
  syncUpdate(nowMs);
  rssiUpdate(nowMs);
  batteryUpdate(nowMs);
}
