// ===== Turn by X degrees, uses the heading ESTIMATED from the wheels (no gyro: check with a protractor) =====
// + degrees = turn LEFT, - degrees = turn RIGHT. Three shapes (4-wheel steering):
//   SPIN   turn on the spot about the rover centre (every wheel at 45 deg)   "T 90"
//   ARC    drive forwards on a circle of a given radius                       "A 30 90"
//   ORBIT  circle a point <radius> straight ahead, cameras keep facing it     "O 50 90"
//          (+ degrees: rover turns left, so it slides to the RIGHT around the point)
#pragma once

enum TurnShape { SPIN, ARC, ORBIT };
TurnShape turnShape = SPIN;
float turnRadiusM = 0;

bool turnActive = false;
bool turnFailed = false;          // last turn timed out (stuck?) or heading unknown
extern bool driveFailed;          // straight.h - telemetry reports driveFailed || turnFailed
float turnTarget = 0;             // radians
uint32_t turnStartMs = 0;
int turnGoodTicks = 0;
float turnBoost = 0;              // extra power while the rover is pushed but does not turn
float turnLastHeading = 0;        // heading at the last real progress
uint32_t turnProgressMs = 0;

void turnStart(float deg, uint32_t nowMs) {
  driveFailed = false;              // a new move: an older DRIVE failure must not be reported for it
  if (!headingKnown()) { turnActive = false; turnFailed = true; return; }
  turnTarget = wrapPi(heading + deg * DEG_TO_RAD);
  turnActive = true;
  turnFailed = false;
  turnStartMs = nowMs;
  turnGoodTicks = 0;
  turnBoost = 0;
  turnLastHeading = heading;
  turnProgressMs = nowMs;
  turnShape = SPIN;
}

void turnStartShaped(float deg, TurnShape shape, float radiusCm, uint32_t nowMs) {
  turnStart(deg, nowMs);
  turnShape = shape;
  turnRadiusM = fabsf(radiusCm) / 100.0f;
}

// Returns spin PWM: + = spin left. Clears turnActive when done.
int turnStep(uint32_t nowMs) {
  float errDeg = wrapPi(turnTarget - heading) * RAD_TO_DEG;
  if (fabsf(errDeg) < TURN_TOL_DEG) {
    if (++turnGoodTicks >= 5) turnActive = false;   // stayed on target for 0.1 s -> done
    return 0;
  }
  turnGoodTicks = 0;
  uint32_t limit = turnShape == SPIN ? TURN_TIMEOUT_MS : ARC_TIMEOUT_MS;
  if (nowMs - turnStartMs > limit) { turnActive = false; turnFailed = true; return 0; }
  if (turnShape == ARC && forwardBlocked()) { turnActive = false; turnFailed = true; return 0; }
  int p = (int)constrain(fabsf(errDeg) * TURN_KP, (float)TURN_MIN_PWM, (float)TURN_MAX_PWM);
  if (turnShape == SPIN) {                           // stands still although pushed (friction): push harder, slowly
    if (steerBusy || fabsf(wrapPi(heading - turnLastHeading)) * RAD_TO_DEG > 1.0f) {
      if (nowMs - turnProgressMs < 60) turnBoost = max(0.0f, turnBoost - 2.0f);   // over ~17 deg/s: less push is enough
      turnLastHeading = heading;
      turnProgressMs = nowMs;
    } else if (nowMs - turnProgressMs > TURN_WAIT_MS) turnBoost = min(turnBoost + 1.0f, (float)(TURN_BOOST_PWM - TURN_MIN_PWM));
    p = min(p + (int)turnBoost, TURN_BOOST_PWM);
  }
  return errDeg > 0 ? p : -p;
}

// spin PWM -> wheel commands (left side back, right side forward = turn left)
void spinToWheels(int spin, int &L, int &R) { L = -spin; R = spin; }

// Turn PWM (+ = left) -> L, R, side for the current shape.
// Rotation rate w = spin / WHEEL_R, so an arc of radius R needs forward = spin * R / WHEEL_R,
// and an orbit around a point R ahead needs side = -spin * R / WHEEL_R.
void turnToWheels(int spin, int &L, int &R, int &side) {
  float p = spin, fwd = 0, sd = 0;
  if (turnShape == ARC)   fwd = fabsf(p) * turnRadiusM / WHEEL_R;
  if (turnShape == ORBIT) sd  = -p * turnRadiusM / WHEEL_R;
  if (turnShape != SPIN) {                       // slow everything down together: keeps the shape
    float total = fabsf(p) + fabsf(fwd) + fabsf(sd);
    float k = 1.0f;
    if (total > ARC_MAX_PWM) k = ARC_MAX_PWM / total;
    if (fabsf(sd) * k > CRAB_MAX_PWM) k = CRAB_MAX_PWM / fabsf(sd);
    p *= k; fwd *= k; sd *= k;
  }
  L = (int)(fwd - p);                            // turn (+ right) = -spin
  R = (int)(fwd + p);
  side = (int)sd;
}
