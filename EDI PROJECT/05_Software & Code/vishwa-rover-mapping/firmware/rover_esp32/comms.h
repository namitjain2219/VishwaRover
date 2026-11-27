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
//    L <n>              blink the sync LED n times (replies "B,<ms>" at each ON)
//    Q <id>             time sync: replies "q,<id>,<esp_ms>" at once (laptop measures delay + clock offset)
#pragma once

void humanTakeover(uint32_t nowMs) {
  lastHumanMs = nowMs;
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
        lastHumanDriveMs = nowMs;
      }
      break;
    }
    case 'S':
      humanTakeover(nowMs);
      turnActive = false;
      driveActive = false;
      humanL = humanR = 0;
      lastHumanDriveMs = nowMs;
      break;
    case 'T': {
      float deg;
      if (sscanf(line + 1, "%f", &deg) == 1) {
        humanTakeover(nowMs);
        humanL = humanR = 0;
        driveActive = false;
        turnStart(deg, nowMs);
      }
      break;
    }
    case 'D': {
      float cm;
      if (sscanf(line + 1, "%f", &cm) == 1) {
        humanTakeover(nowMs);
        humanL = humanR = 0;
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
    case 'E': estop = true; armed = false; humanL = humanR = 0; setMode(MANUAL, nowMs); break;
    case 'R': estop = false; humanL = humanR = 0; lastHumanMs = nowMs; break;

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

void wifiSetup() {
  WiFi.mode(WIFI_STA);
  WiFi.begin(WIFI_SSID, WIFI_PASS);   // does not wait; rover works over USB meanwhile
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
  if (!wifiAnnounced && WiFi.status() == WL_CONNECTED) {
    Serial.print("# WiFi connected, IP = "); Serial.println(WiFi.localIP());
    wifiAnnounced = true;
  }
}
#endif

// ---------- Telemetry, 10x per second ----------
// T,ms,dist,state,outL,outR,estop,mode,x,y,headingDeg,homeDist,armed,autoIn_s,turning,stuck,crumbs,
//   gyroOk,needHelp,homeStep,rssi,battV,battLow,driving,moveFailed
uint32_t lastTelemetryMs = 0;
void sendTelemetry(uint32_t nowMs) {
  if (nowMs - lastTelemetryMs < TELEMETRY_MS) return;
  lastTelemetryMs = nowMs;
  char msg[240];
  snprintf(msg, sizeof(msg),
           "T,%lu,%.1f,%s,%d,%d,%d,%s,%.2f,%.2f,%.1f,%.2f,%d,%.1f,%d,%d,%d,%d,%d,%s,%d,%.2f,%d,%d,%d",
           (unsigned long)nowMs, distanceCm, safetyName[safety], outLeft, outRight, estop ? 1 : 0,
           modeName[mode], poseX, poseY, heading * RAD_TO_DEG, homeDistance(),
           armed ? 1 : 0, autoCountdown(nowMs), turnActive ? 1 : 0, isStalled(nowMs) ? 1 : 0,
           crumbCount, gyroOk ? 1 : 0, needHelp ? 1 : 0, homeStateName[homeState],
           rssiDbm, batteryV, battLow ? 1 : 0, driveActive ? 1 : 0, (driveFailed || turnFailed) ? 1 : 0);
  sendLine(msg);
}
