// ===== Drive straight by an exact distance (uses encoders, gyro keeps it straight) =====
// "D 30" = forward 30 cm, "D -20" = back 20 cm. Used for stop-and-shoot mapping:
// move 20-30 cm -> stop -> cameras take a still, sharp, in-sync pair -> repeat.
#pragma once

bool driveActive = false;
bool driveFailed = false;        // blocked / timed out / position unknown
float driveTargetM = 0;
float driveStartTravel = 0;
float driveHeading = 0;          // heading to hold (radians)
int driveDir = 1;
uint32_t driveStartMs = 0;

void driveStart(float cm, uint32_t nowMs) {
  if (!positionKnown()) { driveActive = false; driveFailed = true; return; }
  driveTargetM = fabsf(cm) / 100.0f;
  driveDir = cm >= 0 ? 1 : -1;
  driveStartTravel = travelled;
  driveHeading = heading;
  driveActive = true;
  driveFailed = false;
  driveStartMs = nowMs;
}

void driveStep(uint32_t nowMs, int &L, int &R) {
  L = R = 0;
  float remaining = driveTargetM - (travelled - driveStartTravel);
  if (remaining < DRIVE_TOL_M) { driveActive = false; return; }                  // arrived
  if (nowMs - driveStartMs > DRIVE_TIMEOUT_MS) { driveActive = false; driveFailed = true; return; }
  if (driveDir > 0 && forwardBlocked()) { driveActive = false; driveFailed = true; return; }

  int base = DRIVE_PWM;
  if (remaining < 0.10f) base = max(DRIVE_MIN_PWM, (int)(DRIVE_PWM * remaining / 0.10f));  // slow down near the end
  float errDeg = wrapPi(driveHeading - heading) * RAD_TO_DEG;
  int steer = (int)constrain(errDeg * HEADING_KP, -40.0f, 40.0f);               // + = steer left
  L = driveDir * base - steer;                                                  // same formula works backwards
  R = driveDir * base + steer;
}
