// ===== Messages from / to the laptop (same text over USB serial and Wi-Fi UDP) =====
//
//  HUMAN commands (any of M / S / T takes control back from autonomy):
//    M <left> <right>   drive, -255..255 each        e.g. "M 150 150"
//    S                  stop
//    T <deg>            turn by degrees (+ left, - right)   e.g. "T 90"
//    G                  go home now
//    X                  start exploring now
//    Y1 / Y0            arm / disarm autonomy (the 15 s rule only works when armed)
//    Z                  set HOME = here (resets position + breadcrumb trail)
//    E                  EMERGENCY stop (latched, also disarms)
//    R                  release emergency stop
//  LAPTOP (no human input):
//    H                  heartbeat: "laptop is alive, human is idle"
//  EXPLORER (accepted only in EXPLORE mode):
//    P <left> <right>   planner drive
//    PT <deg>           planner turn by degrees
//    PG                 planner finished -> return home
//    PD <cm>            planner drive straight by distance
//  MORE HUMAN / TOOL commands:
//    D <cm>             drive straight exactly <cm> (+ forward, - back)   e.g. "D 30"
//  4-WHEEL STEERING (human only - sideways is blind, the ultrasonic looks forward):
//    V <fwd> <side> <turn>  drive any way, -255..255 each (side + = left, turn + = right)
//                           e.g. "V 0 100 0" = crab left. Repeat like M (watchdog).
//    C <deg> <cm>       crab exactly <cm> towards <deg> without turning (0 fwd, 90 left, -90 right)
//    A <radius_cm> <deg> drive forwards on an arc, turning <deg> (+ left)    e.g. "A 30 90"
//    O <radius_cm> <deg> orbit: NOT possible on this rover (motors wired in 2 pairs) -> "move failed"
//    K <deg>            hold all 4 wheels at <deg> (trim check), "K" alone = back to normal
//    K <deg> <1-4>      same for one servo only: 1 = FL, 2 = FR, 3 = RL, 4 = RR   e.g. "K 20 1"
//    L <n>              blink the sync LED n times (replies "B,<ms>" at each ON)
//    W1 / W0            record the magnet sensor: prints "h,<ms>,<% high>" whenever it changes / off
//    Q <id>             time sync: replies "q,<id>,<esp_ms>" at once (laptop measures delay + clock offset)
#pragma once

void humanTakeover(uint32_t nowMs) {
  lastHumanMs = nowMs;
  servoTestDeg = NAN;                         // any human command ends a "K" trim check
  if (mode != MANUAL) setMode(MANUAL, nowMs);
}

void handleCommand(char* line, uint32_t nowMs) {
  while (*line == ' ') line++;
  if (!*line) return;
  lastLaptopMs = nowMs;                       // every message proves the link is alive
  char c = toupper(line[0]);
  char c2 = toupper(line[1]);

  switch (c) {
    case 'H': break;                          // heartbeat only

    case 'M': {
      int l = 0, r = 0;
      if (sscanf(line + 1, "%d %d", &l, &r) == 2) {
        humanTakeover(nowMs);
        turnActive = false;                   // a drive command cancels a human turn / measured move
        driveActive = false;
        humanL = constrain(l, -255, 255);
        humanR = constrain(r, -255, 255);
        humanSide = 0;
        lastHumanDriveMs = nowMs;
      }
      break;
    }
    case 'V': {
      int f = 0, sd = 0, t = 0;
      if (sscanf(line + 1, "%d %d %d", &f, &sd, &t) == 3) {
        humanTakeover(nowMs);
        turnActive = false;
        driveActive = false;
        f = constrain(f, -255, 255); t = constrain(t, -255, 255);
        humanL = constrain(f + t, -255, 255);   // turn + = right, same as M
        humanR = constrain(f - t, -255, 255);
        humanSide = constrain(sd, -255, 255);
        lastHumanDriveMs = nowMs;
      }
      break;
    }
    case 'C': {
      float deg, cm;
      if (sscanf(line + 1, "%f %f", &deg, &cm) == 2) {
        humanTakeover(nowMs);
        humanL = humanR = humanSide = 0;
        turnActive = false;
        driveStartDir(deg, cm, nowMs);
      }
      break;
    }
    case 'O':                                 // impossible: front + rear motors share one signal
      humanTakeover(nowMs);
      humanL = humanR = humanSide = 0;
      turnActive = driveActive = false;
      turnFailed = true;                      // laptop shows "last move failed"
      break;
    case 'A': {
      float radiusCm, deg;
      if (sscanf(line + 1, "%f %f", &radiusCm, &deg) == 2) {
        humanTakeover(nowMs);
        humanL = humanR = humanSide = 0;
        driveActive = false;
        turnStartShaped(deg, ARC, radiusCm, nowMs);
      }
      break;
    }
    case 'K': {
      float deg;
      humanTakeover(nowMs);
      humanL = humanR = humanSide = 0;
      turnActive = driveActive = false;
      int wheel = 0;
      int got = sscanf(line + 1, "%f %d", &deg, &wheel);
      servoTestWheel = (got == 2 && wheel >= 1 && wheel <= NUM_WHEELS) ? wheel - 1 : -1;
      servoTestDeg = (got >= 1) ? constrain(deg, -STEER_MAX_DEG, STEER_MAX_DEG) : NAN;
      break;
    }
    case 'S':
      humanTakeover(nowMs);
      turnActive = false;
      driveActive = false;
      humanL = humanR = humanSide = 0;
      lastHumanDriveMs = nowMs;
      break;
    case 'T': {
      float deg;
      if (sscanf(line + 1, "%f", &deg) == 1) {
        humanTakeover(nowMs);
        humanL = humanR = humanSide = 0;
        driveActive = false;
        turnStart(deg, nowMs);
      }
      break;
    }
    case 'D': {
      float cm;
      if (sscanf(line + 1, "%f", &cm) == 1) {
        humanTakeover(nowMs);
        humanL = humanR = humanSide = 0;
        turnActive = false;
        driveStart(cm, nowMs);
      }
      break;
    }
    case 'L': {
      int n = 3;
      sscanf(line + 1, "%d", &n);
      syncStart(n, nowMs);                    // does not change who is in control
      break;
    }
    case 'W': hallLogOn = (c2 == '1'); hallLogLast = -1; break;   // does not change who is in control
    case 'Q': {
      unsigned long id = 0;
      sscanf(line + 1, "%lu", &id);
      char msg[40];
      snprintf(msg, sizeof(msg), "q,%lu,%lu", id, (unsigned long)nowMs);
      sendLine(msg);
      break;
    }
    case 'G': lastHumanMs = nowMs; startReturnHome(nowMs); break;
    case 'X': lastHumanMs = nowMs; if (safety != FAULT) setMode(EXPLORE, nowMs); break;
    case 'Y':
      lastHumanMs = nowMs;
      armed = (c2 == '1');
      if (!armed && mode != MANUAL) setMode(MANUAL, nowMs);   // disarm stops autonomy
      break;
    case 'Z': lastHumanMs = nowMs; setHomeHere(); crumbCount = 0; break;
    case 'E': estop = true; armed = false; humanL = humanR = humanSide = 0; setMode(MANUAL, nowMs); break;
    case 'R': estop = false; humanL = humanR = humanSide = 0; lastHumanMs = nowMs; break;

    case 'P':
      if (mode != EXPLORE) break;             // explorer is ignored unless we are exploring
      if (c2 == 'T') {
        float deg;
        if (sscanf(line + 2, "%f", &deg) == 1) { driveActive = false; turnStart(deg, nowMs); lastPlannerMs = nowMs; }
      } else if (c2 == 'D') {
        float cm;
        if (sscanf(line + 2, "%f", &cm) == 1) { turnActive = false; driveStart(cm, nowMs); lastPlannerMs = nowMs; }
      } else if (c2 == 'G') {
        startReturnHome(nowMs);
      } else {
        int l = 0, r = 0;
        if (sscanf(line + 1, "%d %d", &l, &r) == 2 && !turnActive && !driveActive) {
          plannerL = constrain(l, -255, 255);
          plannerR = constrain(r, -255, 255);
          lastPlannerMs = nowMs;
        }
      }
      break;
  }
}

char serialBuf[64]; int serialLen = 0;
void readSerial(uint32_t nowMs) {
  while (Serial.available()) {
    char ch = Serial.read();
    if (ch == '\n' || ch == '\r') {
      if (serialLen > 0) { serialBuf[serialLen] = 0; handleCommand(serialBuf, nowMs); serialLen = 0; }
    } else if (serialLen < (int)sizeof(serialBuf) - 1) {
      serialBuf[serialLen++] = ch;
    }
  }
}

#if HAVE_WIFI
bool wifiAnnounced = false;
uint32_t wifiTryMs = 0;

// Switching Wi-Fi on takes a short, big gulp of current. On the battery the 5 V supply dips and the
// low-voltage reset (brown-out) restarted the ESP32 every time, for ever (diary: 9/2 9/2 9/2 ...).
// So that reset is off ONLY while Wi-Fi starts, with the motors stopped. It is back on before the
// rover drives. This rides over a short dip; it can not repair a weak supply.
uint32_t brownOutSaved = 0;
bool brownOutOff = false;

void wifiStartGuard(uint32_t nowMs) {
  if (!brownOutOff) return;
  static uint32_t upSinceMs = 0;
  if (WiFi.status() != WL_CONNECTED) upSinceMs = 0;
  else if (upSinceMs == 0) upSinceMs = nowMs;
  bool settled = upSinceMs != 0 && nowMs - upSinceMs > 1000;
  if (!settled && nowMs < WIFI_START_MS && outLeft == 0 && outRight == 0) return;
  WRITE_PERI_REG(RTC_CNTL_BROWN_OUT_REG, brownOutSaved);
  brownOutOff = false;
  setCpuFrequencyMhz(CPU_MHZ);
  bootMark(3);
  if (settled) bootMark(4);
  Serial.println("# low-voltage reset is on again");
}

// The first attempt after a restart is often refused (29 Dec: 4 of 4 starts). Do not wait WIFI_RETRY_MS then: try again at once.
volatile uint8_t wifiRefused = 0;     // reason code of the last refused / lost connection, 0 = none

// The first two tries look only on the channel that worked last time (quick); after that, search every channel.
uint8_t wifiTries = 0;
void wifiBegin() {
  int channel = wifiTries < 2 ? diary.getUChar("channel", 0) : 0;   // 0 = search all
  if (wifiTries < 255) wifiTries++;
  WiFi.begin(WIFI_SSID, WIFI_PASS, channel);
}

void wifiSetup() {
  WiFi.onEvent([](WiFiEvent_t, WiFiEventInfo_t info) {
    uint8_t why = info.wifi_sta_disconnected.reason;
    if (why != WIFI_REASON_ASSOC_LEAVE) wifiRefused = why;      // ASSOC_LEAVE = our own disconnect()
  }, ARDUINO_EVENT_WIFI_STA_DISCONNECTED);
  setCpuFrequencyMhz(80);             // slowest speed Wi-Fi allows: leaves more current for the radio
  brownOutSaved = READ_PERI_REG(RTC_CNTL_BROWN_OUT_REG);
  WRITE_PERI_REG(RTC_CNTL_BROWN_OUT_REG, 0);
  brownOutOff = true;
  WiFi.persistent(false);             // no flash writes for the Wi-Fi settings
  WiFi.mode(WIFI_STA);
  if (esp_wifi_set_max_tx_power(WIFI_TX_QUARTER_DBM) != ESP_OK) Serial.println("# WiFi: low power setting NOT accepted");
  WiFi.setSleep(false);               // modem sleep adds UDP delay
  wifiBegin();                        // does not wait; rover works over USB meanwhile
  udp.begin(UDP_PORT);
}

void readUdp(uint32_t nowMs) {
  int size = udp.parsePacket();
  while (size > 0) {
    char buf[64];
    int n = udp.read(buf, sizeof(buf) - 1);
    buf[n > 0 ? n : 0] = 0;
    laptopIp = udp.remoteIP(); laptopPort = udp.remotePort();
    char* nl = strpbrk(buf, "\r\n"); if (nl) *nl = 0;
    handleCommand(buf, nowMs);
    size = udp.parsePacket();
  }
  wifiStartGuard(nowMs);
  // Hotspot not there yet, or lost: try again every WIFI_RETRY_MS
  if (WiFi.status() == WL_CONNECTED) { wifiTryMs = nowMs; wifiRefused = 0; wifiTries = 0; }
  else if (nowMs - wifiTryMs > (wifiRefused ? WIFI_AGAIN_MS : WIFI_RETRY_MS)) {
    if (wifiRefused) Serial.printf("# WiFi attempt refused (reason %d)\n", (int)wifiRefused);
    wifiRefused = 0;
    wifiTryMs = nowMs;
    wifiAnnounced = false;
    Serial.printf("# WiFi not connected (status %d), trying again\n", (int)WiFi.status());
    WiFi.disconnect();
    wifiBegin();
  }
  if (!wifiAnnounced && WiFi.status() == WL_CONNECTED) {
    Serial.print("# WiFi connected, IP = "); Serial.println(WiFi.localIP());
    if (!brownOutOff) bootMark(4);
    wifiAnnounced = true;
    if (WiFi.channel() != diary.getUChar("channel", 0)) diary.putUChar("channel", WiFi.channel());   // written only when it changed
  }
}
#endif

// ---------- Telemetry, 10x per second ----------
// T,ms,dist,state,outL,outR,estop,mode,x,y,headingDeg,homeDist,armed,autoIn_s,turning,stuck,crumbs,
//   accelOk,needHelp,homeStep,rssi,battV,battLow,driving,moveFailed,
//   rollDeg,pitchDeg,tiltAlarm,steerFL,steerFR,steerRL,steerRR,steerBusy,
//   hallCount,accelErrors,loopMaxMs   (health: magnet passes, failed sensor reads, longest loop since last line)
// outL / outR = left / right motor pair (both 0 = not moving).
uint32_t lastTelemetryMs = 0;
uint32_t loopMaxMs = 0;
void sendTelemetry(uint32_t nowMs) {
  if (nowMs - lastTelemetryMs < TELEMETRY_MS) return;
  lastTelemetryMs = nowMs;
  char msg[300];
  snprintf(msg, sizeof(msg),
           "T,%lu,%.1f,%s,%d,%d,%d,%s,%.2f,%.2f,%.1f,%.2f,%d,%.1f,%d,%d,%d,%d,%d,%s,%d,%.2f,%d,%d,%d,"
           "%.1f,%.1f,%d,%.0f,%.0f,%.0f,%.0f,%d,%lu,%lu,%lu",
           (unsigned long)nowMs, distanceCm, safetyName[safety], outLeft, outRight, estop ? 1 : 0,
           modeName[mode], poseX, poseY, heading * RAD_TO_DEG, homeDistance(),
           armed ? 1 : 0, autoCountdown(nowMs), turnActive ? 1 : 0, isStalled(nowMs) ? 1 : 0,
           crumbCount, accelOk ? 1 : 0, needHelp ? 1 : 0, homeStateName[homeState],
           rssiDbm, batteryV, battLow ? 1 : 0, driveActive ? 1 : 0, (driveFailed || turnFailed) ? 1 : 0,
           rollDeg, pitchDeg, tiltAlarm ? 1 : 0, steerCmd[FL], steerCmd[FR], steerCmd[RL], steerCmd[RR],
           steerBusy ? 1 : 0, (unsigned long)hallCount, (unsigned long)accelErrors, (unsigned long)loopMaxMs);
  loopMaxMs = 0;
  sendLine(msg);
}
