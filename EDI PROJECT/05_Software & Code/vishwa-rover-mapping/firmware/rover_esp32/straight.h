// ===== Drive straight by an exact distance (uses the wheel sensor + estimated heading) =====
// "D 30" = forward 30 cm, "D -20" = back 20 cm. Used for stop-and-shoot mapping:
// move 20-30 cm -> stop -> cameras take a still, sharp, in-sync pair -> repeat.
// "C -90 30" = crab 30 cm to the RIGHT without turning (4-wheel steering): the body keeps
// facing the same way, so the cameras get a sideways baseline. 0 = forwards, +90 = left.
#pragma once

bool driveActive = false;
bool driveFailed = false;        // blocked / timed out / position unknown
float driveTargetM = 0;
float driveStartTravel = 0;
float driveHeading = 0;          // heading to hold (radians)
float driveDirRad = 0;            // direction of travel in the body frame (0 = forwards, + = left)
uint32_t driveStartMs = 0;

void driveStartDir(float deg, float cm, uint32_t nowMs) {
  turnFailed = false;              // a new move: an older TURN failure must not be reported for it
  if (!positionKnown()) { driveActive = false; driveFailed = true; return; }
  if (cm < 0) { cm = -cm; deg += 180; }
  driveTargetM = cm / 100.0f;
  driveDirRad = wrapPi(deg * DEG_TO_RAD);
  driveStartTravel = travelled;
  driveHeading = heading;
  driveActive = true;
  driveFailed = false;
  driveStartMs = nowMs;
}

void driveStart(float cm, uint32_t nowMs) { driveStartDir(0, cm, nowMs); }

void driveStep(uint32_t nowMs, int &L, int &R, int &side) {
  L = R = side = 0;
  float fwdShare = cosf(driveDirRad), sideShare = sinf(driveDirRad);
  float remaining = driveTargetM - (travelled - driveStartTravel);
  if (remaining < DRIVE_TOL_M) { driveActive = false; return; }                  // arrived
  if (nowMs - driveStartMs > DRIVE_TIMEOUT_MS) { driveActive = false; driveFailed = true; return; }
  if (fwdShare > 0.3f && forwardBlocked()) { driveActive = false; driveFailed = true; return; }

  int base = DRIVE_PWM;
  if (remaining < 0.10f) base = max(DRIVE_MIN_PWM, (int)(DRIVE_PWM * remaining / 0.10f));  // slow down near the end
  float errDeg = wrapPi(driveHeading - heading) * RAD_TO_DEG;
  int steer = (int)constrain(errDeg * HEADING_KP, -40.0f, 40.0f);               // + = steer left
  int fwd = (int)(base * fwdShare);
  L = fwd - steer;                                                              // same formula in any direction
  R = fwd + steer;
  side = (int)(base * sideShare);
}
