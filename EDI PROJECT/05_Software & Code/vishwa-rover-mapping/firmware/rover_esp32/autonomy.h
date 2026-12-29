// ===== Modes: who is in control? =====
//
//  MANUAL       a human drives from the laptop (keyboard)
//  EXPLORE      no human for 15 s, laptop connected -> laptop's explorer drives (P / PT commands)
//  RETURN_HOME  no human + no laptop (link lost), or explore finished / too far / too long
//               -> the ESP32 drives itself back along its breadcrumb trail
//  PARKED       reached home (or gave up because stuck) -> waits for a human
//
//  ANY human command (M, S, T) switches straight back to MANUAL from any mode.
//  Autonomy only ever starts if a human ARMED it ("Y1") in this power-on session.
//  The safety stop + stuck check + watchdog sit underneath ALL modes (motors.h).
#pragma once

enum Mode { MANUAL, EXPLORE, RETURN_HOME, PARKED };
const char* modeName[] = {"MANUAL", "EXPLORE", "HOME", "PARKED"};
Mode mode = MANUAL;
uint32_t modeStartMs = 0;

bool armed = false;               // autonomy allowed? (off at power-on)
bool estop = false;               // emergency stop latch (only "R" releases it)
bool needHelp = false;            // parked because it could not get home

uint32_t lastLaptopMs = 0;        // any message from the laptop (link alive?)
uint32_t lastHumanMs = 0;         // last real human command (15 s timer)
uint32_t lastHumanDriveMs = 0;    // last human M/S (0.5 s drive watchdog)
uint32_t lastPlannerMs = 0;       // last explorer P command
int humanL = 0, humanR = 0, humanSide = 0;
int plannerL = 0, plannerR = 0;

bool linkAlive(uint32_t nowMs) { return lastLaptopMs != 0 && nowMs - lastLaptopMs < LINK_TIMEOUT_MS; }

// ---------- Breadcrumbs: the trail back home ----------
struct Crumb { float x, y; };
Crumb crumbs[MAX_CRUMBS];
int crumbCount = 0;               // home (0,0) is the implicit first point

float distTo(float x, float y) { float dx = x - poseX, dy = y - poseY; return sqrtf(dx * dx + dy * dy); }

void recordCrumb() {
  if (!positionKnown()) return;
  float lx = crumbCount ? crumbs[crumbCount - 1].x : 0;
  float ly = crumbCount ? crumbs[crumbCount - 1].y : 0;
  if (distTo(lx, ly) < CRUMB_SPACING_M) return;

  // Back near home or an older crumb? Forget the loop in between = shorter way home.
  if (distTo(0, 0) < CRUMB_LOOP_CUT_M) { crumbCount = 0; return; }
  for (int i = 0; i < crumbCount - 2; i++) {
    if (distTo(crumbs[i].x, crumbs[i].y) < CRUMB_LOOP_CUT_M) { crumbCount = i + 1; return; }
  }

  if (crumbCount == MAX_CRUMBS) {          // full: keep every 2nd crumb (trail gets coarser)
    int j = 0;
    for (int i = 1; i < crumbCount; i += 2) crumbs[j++] = crumbs[i];
    crumbCount = j;
  }
  crumbs[crumbCount].x = poseX;
  crumbs[crumbCount].y = poseY;
  crumbCount++;
}

// ---------- Return home: follow crumbs backwards, detour around blockages ----------
enum HomeState { FOLLOW, WAIT_BLOCKED, BACKING, DETOUR_TURN, DETOUR_FWD };
const char* homeStateName[] = {"FOLLOW", "WAIT", "BACK", "DTURN", "DFWD"};
HomeState homeState = FOLLOW;
uint32_t homeStateMs = 0;
float detourStartTravel = 0;
int detours = 0;

void setMode(Mode m, uint32_t nowMs) {
  if (m == mode) return;
  mode = m;
  modeStartMs = nowMs;
  turnActive = false;
  driveActive = false;
  plannerL = plannerR = 0;
  homeState = FOLLOW;
  detours = 0;
  if (m != PARKED) needHelp = false;
}

void startReturnHome(uint32_t nowMs) {
  if (!positionKnown()) { setMode(PARKED, nowMs); needHelp = true; return; }  // can't find home without the wheel sensor
  setMode(RETURN_HOME, nowMs);
}

void homeStep(uint32_t nowMs, int &L, int &R) {
  L = R = 0;
  float tx = crumbCount ? crumbs[crumbCount - 1].x : 0;
  float ty = crumbCount ? crumbs[crumbCount - 1].y : 0;
  float d = distTo(tx, ty);

  switch (homeState) {
    case FOLLOW: {
      if (d < ARRIVE_M) {
        if (crumbCount > 0) { crumbCount--; detours = 0; }   // reached this crumb -> next one
        else setMode(PARKED, nowMs);                         // reached HOME
        return;
      }
      if (turnActive) {
        int sd;
        turnToWheels(turnStep(nowMs), L, R, sd);
        if (turnFailed && ++detours > MAX_DETOURS) { setMode(PARKED, nowMs); needHelp = true; }   // can not turn: ask for help
        return;
      }
      float errDeg = wrapPi(atan2f(ty - poseY, tx - poseX) - heading) * RAD_TO_DEG;
      if (fabsf(errDeg) > 25) {                              // facing the wrong way -> spin first
        turnStart(errDeg, nowMs);                            // a full measured turn, with the climbing push (turn.h).
        return;                                              // 29 Dec: a plain spin stood still at 24 deg, for ever
      }
      if (forwardBlocked() || isStalled(nowMs)) {            // something in the way
        homeState = WAIT_BLOCKED; homeStateMs = nowMs;
        return;
      }
      int steer = (int)constrain(errDeg * HOME_KP, -40.0f, 40.0f);   // + = steer left
      L = AUTO_MAX_PWM - steer;
      R = AUTO_MAX_PWM + steer;
      return;
    }
    case WAIT_BLOCKED:                                       // maybe a person walking past
      if (!forwardBlocked() && !isStalled(nowMs)) { homeState = FOLLOW; return; }
      if (nowMs - homeStateMs > BLOCKED_WAIT_MS) {
        if (++detours > MAX_DETOURS) { setMode(PARKED, nowMs); needHelp = true; return; }
        homeState = BACKING; homeStateMs = nowMs; detourStartTravel = travelled;
      }
      return;
    case BACKING:                                            // back up 20 cm
      L = R = -100;
      if (travelled - detourStartTravel > 0.20f || nowMs - homeStateMs > 1500) {
        // try +45, -45, +90, -90 degrees
        float ang = (detours % 2 ? 1.0f : -1.0f) * (detours <= 2 ? 45.0f : 90.0f);
        turnStart(ang, nowMs);
        homeState = DETOUR_TURN;
      }
      return;
    case DETOUR_TURN:
      { int sd; turnToWheels(turnStep(nowMs), L, R, sd); }
      if (!turnActive) { homeState = DETOUR_FWD; homeStateMs = nowMs; detourStartTravel = travelled; }
      return;
    case DETOUR_FWD:                                         // drive 50 cm sideways, then aim again
      if (forwardBlocked()) { homeState = WAIT_BLOCKED; homeStateMs = nowMs; return; }
      L = R = (AUTO_MAX_PWM * 4) / 5;
      if (travelled - detourStartTravel > 0.50f || nowMs - homeStateMs > 4000) homeState = FOLLOW;
      return;
  }
}

// ---------- The mode manager (every control tick) ----------
// Decides the wheel commands L, R for this tick. driveMotors() then applies safety.
void autonomyStep(uint32_t nowMs, int &L, int &R, int &side, bool &autoLimit) {
  L = R = side = 0;
  autoLimit = (mode != MANUAL);
  if (estop) return;

  // Too steep (rough ground): autonomy gives up and waits for a human
  if (tiltAlarm && (mode == EXPLORE || mode == RETURN_HOME)) {
    setMode(PARKED, nowMs);
    needHelp = true;
    return;
  }

  bool link = linkAlive(nowMs);

  switch (mode) {
    case MANUAL:
      // Laptop gone in the middle of a measured move: nobody can press stop any more, so stop here.
      // (The laptop programs send "H" at least once a second while a move runs.)
      if (!link && (turnActive || driveActive)) {
        if (turnActive) turnFailed = true; else driveFailed = true;
        turnActive = driveActive = false;
      }
      if (turnActive) turnToWheels(turnStep(nowMs), L, R, side);
      else if (driveActive) driveStep(nowMs, L, R, side);
      else if (nowMs - lastHumanDriveMs < CMD_TIMEOUT_MS) { L = humanL; R = humanR; side = humanSide; }

      // THE 15-SECOND RULE
      if (armed && !turnActive && !driveActive && nowMs - lastHumanMs > AUTO_IDLE_MS) {
        if (!link)                                      startReturnHome(nowMs);  // nobody there -> come back
        else if (safety != FAULT && !battCritical)      setMode(EXPLORE, nowMs); // laptop there -> explore + map
      }
      break;

    case EXPLORE:
      if (!link)                                         { startReturnHome(nowMs); break; }
      if (positionKnown() && homeDistance() > GEOFENCE_M) { startReturnHome(nowMs); break; }
      if (nowMs - modeStartMs > EXPLORE_MAX_MS)          { startReturnHome(nowMs); break; }
      if (battCritical || wifiWeak)                      { startReturnHome(nowMs); break; }  // go back while we still can
      if (turnActive) turnToWheels(turnStep(nowMs), L, R, side);
      else if (driveActive) driveStep(nowMs, L, R, side);
      else if (nowMs - lastPlannerMs < CMD_TIMEOUT_MS) { L = plannerL; R = plannerR; }
      break;

    case RETURN_HOME:
      homeStep(nowMs, L, R);
      break;

    case PARKED:
      break;                                             // wait for a human
  }
}

// Seconds until autonomy starts (for the laptop screen), -1 = not counting
float autoCountdown(uint32_t nowMs) {
  if (mode != MANUAL || !armed || estop) return -1;
  long left = (long)AUTO_IDLE_MS - (long)(nowMs - lastHumanMs);
  return left > 0 ? left / 1000.0f : 0;
}
