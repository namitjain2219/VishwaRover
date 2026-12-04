// ===== Motors + steering: 4 wheel modules (DRV8833 motor + MG90S servo each) =====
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
//
// Final stage for EVERY command (human, planner or return home):
//   speed limit -> safety (forward only) -> tilt -> stuck pause -> steering -> ramp -> drivers
#pragma once

const int  MOTOR_IN1[NUM_WHEELS] = {PIN_FL_IN1, PIN_FR_IN1, PIN_RL_IN1, PIN_RR_IN1};
const int  MOTOR_IN2[NUM_WHEELS] = {PIN_FL_IN2, PIN_FR_IN2, PIN_RL_IN2, PIN_RR_IN2};
const bool MOTOR_INV[NUM_WHEELS] = {INVERT_FL, INVERT_FR, INVERT_RL, INVERT_RR};
const int  SERVO_PIN[NUM_WHEELS] = {PIN_SERVO_FL, PIN_SERVO_FR, PIN_SERVO_RL, PIN_SERVO_RR};
const float SERVO_TRIM[NUM_WHEELS] = {TRIM_FL, TRIM_FR, TRIM_RL, TRIM_RR};
const int  SERVO_DIR[NUM_WHEELS] = {SERVO_DIR_FL, SERVO_DIR_FR, SERVO_DIR_RL, SERVO_DIR_RR};

uint32_t stallUntilMs = 0;               // motors resting after a stall until this time
uint32_t pushStartMs[NUM_WHEELS] = {0, 0, 0, 0};
bool pushing[NUM_WHEELS] = {false, false, false, false};
int stallEvents = 0;
uint32_t steerWaitUntilMs = 0;           // motors wait for the servos until this time
bool steerBusy = false;                  // telemetry: wheels still turning to their angle
float servoTestDeg = NAN;                // "K <deg>": hold all wheels at this angle (trim check)

// ---------- PWM (motors 20 kHz, servos 50 Hz) ----------
#define SERVO_FREQ_HZ 50
#define SERVO_BITS    14                 // 16384 steps per 20 ms
#if ESP_ARDUINO_VERSION_MAJOR < 3
int pwmChannelOf[40];                    // core 2.x: pin -> LEDC channel
#endif

void pwmSetup(int pin, uint32_t freq, uint8_t bits) {
#if ESP_ARDUINO_VERSION_MAJOR >= 3
  ledcAttach(pin, freq, bits);           // core 3+ picks a channel + timer per frequency
#else
  static int next = 0;                   // channels 0-7 = motors (20 kHz), 8-11 = servos (50 Hz)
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

// DRV8833: forward = IN1 PWM / IN2 low, reverse = the opposite, both high = brake
void setMotor(int i, int value) {
  if (MOTOR_INV[i]) value = -value;
  int duty = abs(value) * MOTOR_MAX_PWM / 255;
  int full = (1 << PWM_BITS) - 1;
  if (value > 0)      { pwmWrite(MOTOR_IN1[i], duty); pwmWrite(MOTOR_IN2[i], 0); }
  else if (value < 0) { pwmWrite(MOTOR_IN1[i], 0);    pwmWrite(MOTOR_IN2[i], duty); }
  else                { pwmWrite(MOTOR_IN1[i], full); pwmWrite(MOTOR_IN2[i], full); }   // brake = stops fast
}

void setServo(int i, float deg) {
  float a = SERVO_DIR[i] * constrain(deg + SERVO_TRIM[i], -STEER_MAX_DEG, STEER_MAX_DEG);
  float us = (SERVO_MIN_US + SERVO_MAX_US) / 2.0f + a * (SERVO_MAX_US - SERVO_MIN_US) / 180.0f;
  pwmWrite(SERVO_PIN[i], (uint32_t)(us * (1 << SERVO_BITS) / 20000.0f));
}

void motorsSetup() {
  for (int i = 0; i < NUM_WHEELS; i++) {
    pwmSetup(MOTOR_IN1[i], PWM_FREQ_HZ, PWM_BITS);
    pwmSetup(MOTOR_IN2[i], PWM_FREQ_HZ, PWM_BITS);
    setMotor(i, 0);
  }
  for (int i = 0; i < NUM_WHEELS; i++) {
    pwmSetup(SERVO_PIN[i], SERVO_FREQ_HZ, SERVO_BITS);
    setServo(i, 0);                      // all wheels straight
    delay(60);                           // one at a time: spreads the start-up current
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

// One wheel: pushed hard but no encoder pulse for STALL_MS -> stuck
bool wheelStuck(int i, uint32_t nowMs) {
  if (abs(wheelOut[i]) < STALL_PWM) { pushing[i] = false; return false; }
  if (!pushing[i]) { pushing[i] = true; pushStartMs[i] = nowMs; }
  uint32_t since = (int32_t)(pulseSeenMs[i] - pushStartMs[i]) > 0 ? pulseSeenMs[i] : pushStartMs[i];
  return nowMs - since > STALL_MS;
}

// Pick the steering angle for a wanted wheel direction (deg, -180..180).
// A wheel can point either way along its line, so of the angles that fit the
// +-90 servo range, take the one closest to where the wheel already points
// (no 180 deg flips when the direction wobbles around +-90). sign = -1: roll backwards.
float chooseAngle(float want, float current, int &sign) {
  float best = want; sign = 1; float bestErr = 1e9;
  for (int k = -1; k <= 1; k++) {
    float a = want + k * 180.0f;
    if (fabsf(a) > STEER_MAX_DEG + 5.0f) continue;
    float err = fabsf(a - current);
    if (err < bestErr) { bestErr = err; best = a; sign = (k == 0) ? 1 : -1; }
  }
  return constrain(best, -STEER_MAX_DEG, STEER_MAX_DEG);
}

void driveMotors(int L, int R, int side, bool autoLimit, uint32_t nowMs) {
  if (autoLimit) {
    L = constrain(L, -AUTO_MAX_PWM, AUTO_MAX_PWM);
    R = constrain(R, -AUTO_MAX_PWM, AUTO_MAX_PWM);
    side = 0;                                  // sideways is blind: never in autonomy
  }
  side = constrain(side, -CRAB_MAX_PWM, CRAB_MAX_PWM);

  float fwd  = (L + R) / 2.0f;                 // forward part
  float turn = (L - R) / 2.0f;                 // turning part (+ = right)
  if (fwd > 0) {                               // ONLY forward is limited; reverse + pure spins stay free
    float k = forwardScale();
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
  float speed[NUM_WHEELS], maxSpeed = 0;
  bool moving = fabsf(fwd) > 0.5f || fabsf(turn) > 0.5f || abs(side) > 0;
  for (int i = 0; i < NUM_WHEELS; i++) {
    float wx = fwd + turn * WHEEL_Y[i] / WHEEL_R;
    float wy = side - turn * WHEEL_X[i] / WHEEL_R;
    speed[i] = sqrtf(wx * wx + wy * wy);
    if (moving && speed[i] > 0.5f) {
      int sign;
      steerTarget[i] = chooseAngle(atan2f(wy, wx) * RAD_TO_DEG, steerTarget[i], sign);
      speed[i] *= sign;
    } else {
      speed[i] = 0;                            // keep the last angle: no twitching when stopping
    }
    maxSpeed = max(maxSpeed, fabsf(speed[i]));
  }
  if (maxSpeed > 255) for (int i = 0; i < NUM_WHEELS; i++) speed[i] *= 255.0f / maxSpeed;

  if (!isnan(servoTestDeg)) {                  // "K" trim check: wheels held at one angle, no driving
    for (int i = 0; i < NUM_WHEELS; i++) { steerTarget[i] = servoTestDeg; speed[i] = 0; }
  }

  // ---- steering: move the servos (slew-limited), wait for big changes ----
  float worst = 0;
  for (int i = 0; i < NUM_WHEELS; i++) {
    float err = steerTarget[i] - steerCmd[i];
    worst = max(worst, fabsf(err));
    steerCmd[i] += constrain(err, -STEER_SLEW_DEG, STEER_SLEW_DEG);
    setServo(i, steerCmd[i]);
  }
  if (worst > STEER_HOLD_DEG) steerWaitUntilMs = nowMs + STEER_SETTLE_MS;
  steerBusy = (int32_t)(steerWaitUntilMs - nowMs) > 0;
  if (steerBusy) for (int i = 0; i < NUM_WHEELS; i++) speed[i] = 0;   // don't drag tyres sideways

  // ---- ramp + drivers ----
  for (int i = 0; i < NUM_WHEELS; i++) {
    wheelOut[i] = ramp(wheelOut[i], (int)speed[i]);
    setMotor(i, wheelOut[i]);
  }
  outLeft  = abs(wheelOut[FL]) >= abs(wheelOut[RL]) ? wheelOut[FL] : wheelOut[RL];
  outRight = abs(wheelOut[FR]) >= abs(wheelOut[RR]) ? wheelOut[FR] : wheelOut[RR];

#if ENCODERS_ENABLED
  if (!isStalled(nowMs)) {
    bool stuck = false;
    for (int i = 0; i < NUM_WHEELS; i++) stuck |= wheelStuck(i, nowMs);
    if (stuck) {
      stallUntilMs = nowMs + STALL_PAUSE_MS;
      for (int i = 0; i < NUM_WHEELS; i++) pushing[i] = false;
      stallEvents++;
    }
  }
#endif
}
