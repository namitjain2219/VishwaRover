// ===== Turn by X degrees (spin in place, uses gyro / encoder heading) =====
// + degrees = turn LEFT, - degrees = turn RIGHT
#pragma once

bool turnActive = false;
bool turnFailed = false;          // last turn timed out (stuck?) or heading unknown
float turnTarget = 0;             // radians
uint32_t turnStartMs = 0;
int turnGoodTicks = 0;

void turnStart(float deg, uint32_t nowMs) {
  if (!headingKnown()) { turnActive = false; turnFailed = true; return; }
  turnTarget = wrapPi(heading + deg * DEG_TO_RAD);
  turnActive = true;
  turnFailed = false;
  turnStartMs = nowMs;
  turnGoodTicks = 0;
}

// Returns spin PWM: + = spin left. Clears turnActive when done.
int turnStep(uint32_t nowMs) {
  float errDeg = wrapPi(turnTarget - heading) * RAD_TO_DEG;
  if (fabsf(errDeg) < TURN_TOL_DEG) {
    if (++turnGoodTicks >= 5) turnActive = false;   // stayed on target for 0.1 s -> done
    return 0;
  }
  turnGoodTicks = 0;
  if (nowMs - turnStartMs > TURN_TIMEOUT_MS) { turnActive = false; turnFailed = true; return 0; }
  int p = (int)constrain(fabsf(errDeg) * TURN_KP, (float)TURN_MIN_PWM, (float)TURN_MAX_PWM);
  return errDeg > 0 ? p : -p;
}

// spin PWM -> wheel commands (left wheel back, right wheel forward = turn left)
void spinToWheels(int spin, int &L, int &R) { L = -spin; R = spin; }
