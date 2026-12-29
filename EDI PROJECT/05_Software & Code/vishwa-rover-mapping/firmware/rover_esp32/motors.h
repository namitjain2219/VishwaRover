// ===== Motors + steering: 4 steering servos + 2 motor groups (left pair, right pair) =====
//
// Everything above this file still thinks in the old "left / right wheel" way
// (L, R from the keyboard, turns, measured moves, return home), plus an optional
// sideways part. This file turns that into 4 steering angles + 4 wheel speeds:
//
//   fwd  = (L + R) / 2      forwards
//   turn = (L - R) / 2      + = turn RIGHT (same meaning as before)
//   side                    + = slide LEFT (crab), only from a human
//
//   wheel i must move at  (wx, wy) = (fwd + turn*y_i/r,  side - turn*x_i/r)
//   -> steering angle = atan2(wy, wx), speed = length.  A pure turn spins the
//   rover about its centre with every wheel at 45 deg.
//   The front and rear motor of a side share one driver channel, so both always get
//   the same command (their average). Exact for straight, crab, arc and spin. An orbit
//   needs different front and rear speeds, so the "O" command is refused (comms.h).
//
// Final stage for EVERY command (human, planner or return home):
//   speed limit -> safety (forward only) -> tilt -> stuck pause -> steering -> ramp -> drivers
#pragma once

enum { LEFT_SIDE = 0, RIGHT_SIDE = 1 };                  // wheel i is on side i % 2
const int  MOTOR_FWD[2] = {PIN_M1, PIN_M3};
const int  MOTOR_REV[2] = {PIN_M2, PIN_M4};
const bool MOTOR_INV[2] = {INVERT_LEFT, INVERT_RIGHT};
const int  SERVO_PIN[NUM_WHEELS] = {PIN_SERVO_FL, PIN_SERVO_FR, PIN_SERVO_RL, PIN_SERVO_RR};
const float SERVO_TRIM[NUM_WHEELS] = {TRIM_FL, TRIM_FR, TRIM_RL, TRIM_RR};
const int  SERVO_DIR[NUM_WHEELS] = {SERVO_DIR_FL, SERVO_DIR_FR, SERVO_DIR_RL, SERVO_DIR_RR};

uint32_t stallUntilMs = 0;               // motors resting after a stall until this time
int stallEvents = 0;
uint32_t steerWaitUntilMs = 0;           // motors wait for the servos until this time
bool steerBusy = false;                  // telemetry: wheels still turning to their angle
float servoTestDeg = NAN;                // "K <deg>": hold all wheels at this angle (trim check)
int steerNow = 0;                        // the one servo that may move at the moment
uint32_t steerUsedMs = 0;                // last time the rover moved or steered
int servoTestWheel = -1;                 // "K <deg> <1-4>": only this servo, -1 = all

// ---------- PWM (motors PWM_FREQ_HZ, servos 50 Hz) ----------
#define SERVO_FREQ_HZ 50
#define SERVO_BITS    14                 // 16384 steps per 20 ms
#if ESP_ARDUINO_VERSION_MAJOR < 3
int pwmChannelOf[40];                    // core 2.x: pin -> LEDC channel
#endif

void pwmSetup(int pin, uint32_t freq, uint8_t bits) {
#if ESP_ARDUINO_VERSION_MAJOR >= 3
  ledcAttach(pin, freq, bits);           // core 3+ picks a channel + timer per frequency
#else
  static int next = 0;                   // channels 0-3 = motors, 4-7 = servos (each pair shares a timer)
  pwmChannelOf[pin] = next;
  ledcSetup(next, freq, bits);
  ledcAttachPin(pin, next);
  next++;
#endif
}

void pwmWrite(int pin, uint32_t duty) {
#if ESP_ARDUINO_VERSION_MAJOR >= 3
  ledcWrite(pin, duty);
#else
  ledcWrite(pwmChannelOf[pin], duty);
#endif
}

// forward = FWD pin PWM / REV pin low, reverse = the opposite, both high = brake
void setMotor(int side, int value) {
  if (MOTOR_INV[side]) value = -value;
  int duty = (int)(abs(value) * (side == LEFT_SIDE ? LEFT_POWER : RIGHT_POWER) * MOTOR_MAX_PWM / 255);
  int full = (1 << PWM_BITS) - 1;
  if (value > 0)      { pwmWrite(MOTOR_REV[side], 0);    pwmWrite(MOTOR_FWD[side], duty); }
  else if (value < 0) { pwmWrite(MOTOR_FWD[side], 0);    pwmWrite(MOTOR_REV[side], duty); }
  else                { pwmWrite(MOTOR_FWD[side], full); pwmWrite(MOTOR_REV[side], full); }   // brake = stops fast
}

void setServo(int i, float deg) {
  float a = SERVO_DIR[i] * constrain(deg + SERVO_TRIM[i], -STEER_MAX_DEG, STEER_MAX_DEG);
  float us = (SERVO_MIN_US + SERVO_MAX_US) / 2.0f + a * (SERVO_MAX_US - SERVO_MIN_US) / 180.0f;
  pwmWrite(SERVO_PIN[i], (uint32_t)(us * (1 << SERVO_BITS) / 20000.0f));
}

void servosOff() { for (int i = 0; i < NUM_WHEELS; i++) pwmWrite(SERVO_PIN[i], 0); }

void motorsSetup() {
  for (int i = 0; i < 2; i++) {
    pwmSetup(MOTOR_FWD[i], PWM_FREQ_HZ, PWM_BITS);
    pwmSetup(MOTOR_REV[i], PWM_FREQ_HZ, PWM_BITS);
    setMotor(i, 0);
  }
  for (int i = 0; i < NUM_WHEELS; i++) {
    pwmSetup(SERVO_PIN[i], SERVO_FREQ_HZ, SERVO_BITS);
    setServo(i, 0);                      // all wheels straight
    delay(250);                          // one at a time: spreads the start-up current
  }
}

bool isStalled(uint32_t nowMs) { return (int32_t)(stallUntilMs - nowMs) > 0; }

// Slowing down / stopping happens instantly. Speeding up is gradual.
int ramp(int current, int target) {
  if (target == 0) return 0;
  bool sameDir = (current >= 0) == (target >= 0);
  if (sameDir && abs(target) <= abs(current)) return target;
  return current + constrain(target - current, -RAMP_STEP, RAMP_STEP);
}

// Angles for the front + rear wheel of one side. A wheel can point either way along its
// line (sign -1 = roll backwards), but both share one motor command, so both need the SAME
// sign. Of the signs that fit the +-90 servo range, take the one with the least steering.
void chooseSideAngles(const float want[2], const float current[2], float best[2], int &sign) {
  float bestErr = 1e9; sign = 1;
  for (int s = 1; s >= -1; s -= 2) {
    float a[2], err = 0;
    bool fits = true;
    for (int k = 0; k < 2; k++) {
      a[k] = want[k];
      if (s < 0) a[k] += want[k] > 0 ? -180.0f : 180.0f;
      if (fabsf(a[k]) > STEER_MAX_DEG + 5.0f) fits = false;
      err += fabsf(a[k] - current[k]);
    }
    if (fits && err < bestErr) {
      bestErr = err; sign = s;
      for (int k = 0; k < 2; k++) best[k] = constrain(a[k], -STEER_MAX_DEG, STEER_MAX_DEG);
    }
  }
}

// Ramp, plus a short stronger push when a side starts from standstill.
// Target 0 (obstacle, stop, stuck) always wins: no kick then.
int rampWithKick(int side, int current, int target, uint32_t nowMs) {
  static uint32_t kickUntilMs[2] = {0, 0};
  if (target != 0 && current == 0) kickUntilMs[side] = nowMs + KICK_MS;
  bool kicking = (int32_t)(kickUntilMs[side] - nowMs) > 0;
  if (kicking && abs(target) >= KICK_MIN_TARGET && abs(target) < KICK_PWM) return target > 0 ? KICK_PWM : -KICK_PWM;
  return ramp(current, target);
}

void driveMotors(int L, int R, int side, bool autoLimit, uint32_t nowMs) {
  if (autoLimit) {
    int lim = L == -R ? TURN_BOOST_PWM : AUTO_MAX_PWM;   // turning on the spot may need more push than driving
    L = constrain(L, -lim, lim);
    R = constrain(R, -lim, lim);
    side = 0;                                  // sideways is blind: never in autonomy
  }
  side = constrain(side, -CRAB_MAX_PWM, CRAB_MAX_PWM);

  float fwd  = (L + R) / 2.0f;                 // forward part
  float turn = (L - R) / 2.0f;                 // turning part (+ = right)
  if (fwd > 0) {                               // ONLY forward is limited; reverse + pure spins stay free
    float k = forwardScale();
    if (k > 0) k = max(k, min(1.0f, MIN_MOVE_PWM / fwd));   // slow, but still able to move (STOP stays 0)
    fwd *= k;
    if (k > 0) turn *= k;                      // slow the turn too, so an arc keeps its radius (SLOW zone);
  }                                            // at k = 0 the turn stays: the rover can still spin away

  if (tiltAlarm) {                             // steep ground: autonomy stops, a human may creep
    float lim = autoLimit ? 0 : TILT_HUMAN_MAX_PWM;
    fwd  = constrain(fwd,  -lim, lim);
    turn = constrain(turn, -lim, lim);
    side = constrain(side, (int)-lim, (int)lim);
  }
  if (isStalled(nowMs)) { fwd = 0; turn = 0; side = 0; }

  // ---- what each wheel must do ----
  float speed[2] = {0, 0};                     // left pair, right pair
  bool moving = fabsf(fwd) > 0.5f || fabsf(turn) > 0.5f || abs(side) > 0;
  if (moving) {
    for (int s = 0; s < 2; s++) {
      const int wheel[2] = {s, s + 2};         // front, rear wheel of this side
      float want[2], now[2], angle[2], size = 0;
      for (int k = 0; k < 2; k++) {
        int i = wheel[k];
        float wx = fwd + turn * WHEEL_Y[i] / WHEEL_R;
        float wy = side - turn * WHEEL_X[i] / WHEEL_R;
        want[k] = atan2f(wy, wx) * RAD_TO_DEG;
        now[k] = angle[k] = steerTarget[i];
        size += sqrtf(wx * wx + wy * wy) / 2;
      }
      if (size < 0.5f) continue;               // this side stands still: keep its angles
      int sign;
      chooseSideAngles(want, now, angle, sign);
      for (int k = 0; k < 2; k++) steerTarget[wheel[k]] = angle[k];
      speed[s] = size * sign;
    }
  }                                            // not moving: keep the last angles, no twitching
  float maxSpeed = max(fabsf(speed[0]), fabsf(speed[1]));
  if (maxSpeed > 255) for (int s = 0; s < 2; s++) speed[s] *= 255.0f / maxSpeed;

  if (!isnan(servoTestDeg)) {                  // "K" trim check: wheels held at one angle, no driving
    for (int i = 0; i < NUM_WHEELS; i++)       // one wheel: the others stay where they are ("K 0" = all straight)
      if (servoTestWheel < 0 || servoTestWheel == i) steerTarget[i] = servoTestDeg;
    speed[0] = speed[1] = 0;
  }

  // ---- steering: one servo at a time (the 5 V supply can not start four together), wait for big changes ----
  float worst = 0;
  for (int i = 0; i < NUM_WHEELS; i++) worst = max(worst, fabsf(steerTarget[i] - steerCmd[i]));
  float left = STEER_SLEW_DEG;               // degrees to share in this tick; a finished wheel passes the rest on
  for (int k = 0; k < NUM_WHEELS && left > 0; k++) {
    float step = constrain(steerTarget[steerNow] - steerCmd[steerNow], -left, left);
    steerCmd[steerNow] += step;
    left -= fabsf(step);
    if (left > 0) steerNow = (steerNow + 1) % NUM_WHEELS;
  }
  if (moving || worst > 0 || !isnan(servoTestDeg)) steerUsedMs = nowMs;
  if (STEER_REST_MS > 0 && nowMs - steerUsedMs > STEER_REST_MS) servosOff();
  else for (int i = 0; i < NUM_WHEELS; i++) setServo(i, steerCmd[i]);
  if (worst > STEER_HOLD_DEG) steerWaitUntilMs = nowMs + STEER_SETTLE_MS;
  steerBusy = (int32_t)(steerWaitUntilMs - nowMs) > 0;
  if (steerBusy) speed[0] = speed[1] = 0;   // don't drag tyres sideways

  // ---- ramp + drivers ----
  outLeft  = rampWithKick(LEFT_SIDE,  outLeft,  (int)speed[LEFT_SIDE], nowMs);
  outRight = rampWithKick(RIGHT_SIDE, outRight, (int)speed[RIGHT_SIDE], nowMs);
  setMotor(LEFT_SIDE, outLeft);
  setMotor(RIGHT_SIDE, outRight);

#if ENCODERS_ENABLED
  if (!isStalled(nowMs) && wheelStuck(HALL_ON_LEFT ? outLeft : outRight)) {
    stallUntilMs = nowMs + STALL_PAUSE_MS;
    rollNoPulse = 0;                           // start counting again after the rest
    stallEvents++;
  }
#endif
}
