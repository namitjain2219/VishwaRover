// ===== Position tracking: 4 wheel encoders + steering angles + MPU6050 =====
// The rover keeps track of where it is compared to HOME (where it was switched on
// or where the "Z" command was sent):   x, y in metres, heading in radians (left = +).
// Each wheel rolls in the direction it is steered, so the rover can move sideways:
// the wheels give a body-frame move (dx forwards, dy left, dTheta), the gyro gives
// the heading (much better than wheels on rough ground, where tyres slip).
// The accelerometer gives roll / pitch for the tilt safety and for levelling maps.
#pragma once
#include <Wire.h>

float wrapPi(float a) {               // keep an angle between -180 and +180 degrees
  while (a >  PI) a -= 2 * PI;
  while (a < -PI) a += 2 * PI;
  return a;
}

float poseX = 0, poseY = 0;           // metres from home
float heading = 0;                    // radians, 0 = direction it faced at home, + = turned left
float travelled = 0;                  // total distance driven (m), used for measured moves + detours
bool  gyroOk = false;
float gyroBias = 0;                   // gyro reading when perfectly still (deg/s)
float rollDeg = 0, pitchDeg = 0;      // + roll = left side up, + pitch = nose up (smoothed)
float tiltDeg = 0;                    // total tilt from level, any direction
bool  tiltAlarm = false;              // tilted more than TILT_STOP_DEG (clears below TILT_CLEAR_DEG)

bool positionKnown() { return ENCODERS_ENABLED; }
bool headingKnown()  { return ENCODERS_ENABLED || gyroOk; }
float homeDistance() { return sqrtf(poseX * poseX + poseY * poseY); }

// ---------- Encoders (interrupts count the slots) ----------
const int ENC_PIN[NUM_WHEELS] = {PIN_ENC_FL, PIN_ENC_FR, PIN_ENC_RL, PIN_ENC_RR};
volatile uint32_t encCount[NUM_WHEELS] = {0, 0, 0, 0};
volatile uint32_t encLastUs[NUM_WHEELS] = {0, 0, 0, 0};
uint32_t lastCount[NUM_WHEELS] = {0, 0, 0, 0};
uint32_t pulseSeenMs[NUM_WHEELS] = {0, 0, 0, 0};  // last time each wheel actually turned
int lastDir[NUM_WHEELS] = {1, 1, 1, 1};           // LM393 can't tell direction -> use the motor command

// Not "inline": inline + IRAM_ATTR breaks the link on ESP32 core 2.x ("dangerous relocation: l32r").
static void IRAM_ATTR encPulse(int i) {
  uint32_t t = micros();
  if (t - encLastUs[i] > ENC_DEBOUNCE_US) { encCount[i] = encCount[i] + 1; encLastUs[i] = t; }
}
void IRAM_ATTR onEncFL() { encPulse(FL); }
void IRAM_ATTR onEncFR() { encPulse(FR); }
void IRAM_ATTR onEncRL() { encPulse(RL); }
void IRAM_ATTR onEncRR() { encPulse(RR); }

const float M_PER_PULSE = PI * WHEEL_DIAMETER_M / ENC_PULSES_PER_REV;

// ---------- MPU6050 (direct I2C, no library needed) ----------
bool mpuWrite(uint8_t reg, uint8_t val) {
  Wire.beginTransmission(MPU_ADDR);
  Wire.write(reg);
  Wire.write(val);
  return Wire.endTransmission() == 0;
}

// One burst read: accelerometer (g) + gyro Z (deg/s)
bool mpuRead(float &ax, float &ay, float &az, float &gzDps) {
  Wire.beginTransmission(MPU_ADDR);
  Wire.write(0x3B);                        // ACCEL_XOUT_H ... GYRO_ZOUT_L = 14 bytes
  if (Wire.endTransmission(false) != 0) return false;
  if (Wire.requestFrom((uint8_t)MPU_ADDR, (uint8_t)14) != 14) return false;
  int16_t r[7];
  for (int i = 0; i < 7; i++) r[i] = (int16_t)((Wire.read() << 8) | Wire.read());
  ax = r[0] / 16384.0f;                    // +-2 g range -> 16384 per g
  ay = r[1] / 16384.0f;
  az = r[2] / 16384.0f * ACCEL_Z_SIGN;
  gzDps = r[6] / 131.0f;                   // +-250 deg/s range -> 131 per deg/s
  return true;
}

void odometrySetup() {
#if ENCODERS_ENABLED
  for (int i = 0; i < NUM_WHEELS; i++) pinMode(ENC_PIN[i], INPUT);
  attachInterrupt(digitalPinToInterrupt(PIN_ENC_FL), onEncFL, RISING);
  attachInterrupt(digitalPinToInterrupt(PIN_ENC_FR), onEncFR, RISING);
  attachInterrupt(digitalPinToInterrupt(PIN_ENC_RL), onEncRL, RISING);
  attachInterrupt(digitalPinToInterrupt(PIN_ENC_RR), onEncRR, RISING);
#endif
#if GYRO_ENABLED
  Wire.begin(PIN_SDA, PIN_SCL);
  Wire.setClock(400000);
  gyroOk = mpuWrite(0x6B, 0x00)            // wake up
        && mpuWrite(0x1A, 0x03)            // low-pass filter ~44 Hz (less vibration noise)
        && mpuWrite(0x1B, 0x00)            // gyro +-250 deg/s
        && mpuWrite(0x1C, 0x00);           // accel +-2 g
  if (gyroOk) {
    delay(100);
    float sum = 0;                         // measure the bias while the rover is still
    for (int i = 0; i < GYRO_CAL_SAMPLES; i++) {
      float ax, ay, az, g;
      if (!mpuRead(ax, ay, az, g)) { gyroOk = false; break; }
      sum += g;
      delay(3);
    }
    if (gyroOk) gyroBias = sum / GYRO_CAL_SAMPLES;
  }
#endif
}

uint32_t lastOdoUs = 0;
uint32_t lastMovingMs = 0;                 // last time any motor was powered

// Call every control tick. Uses what motors.h sent last tick (wheelOut, steerCmd).
void odometryUpdate(uint32_t nowMs) {
  uint32_t nowUs = micros();
  float dt = (nowUs - lastOdoUs) / 1e6f;
  lastOdoUs = nowUs;
  if (dt <= 0 || dt > 0.2f) dt = CONTROL_TICK_MS / 1000.0f;

  bool anyPowered = false;
  for (int i = 0; i < NUM_WHEELS; i++) {
    if (wheelOut[i] != 0) { lastDir[i] = wheelOut[i] > 0 ? 1 : -1; anyPowered = true; }
  }
  if (anyPowered) lastMovingMs = nowMs;
  bool still = (nowMs - lastMovingMs) > 1000;   // motors off for 1 s

  // ---- wheels -> body-frame move ----
  float dx = 0, dy = 0, dThetaWheels = 0;
#if ENCODERS_ENABLED
  float d[NUM_WHEELS];
  noInterrupts();
  uint32_t c[NUM_WHEELS];
  for (int i = 0; i < NUM_WHEELS; i++) c[i] = encCount[i];
  interrupts();
  float num = 0, den = 0;
  for (int i = 0; i < NUM_WHEELS; i++) {
    uint32_t p = c[i] - lastCount[i];
    lastCount[i] = c[i];
    if (p) pulseSeenMs[i] = nowMs;
    d[i] = p * M_PER_PULSE * lastDir[i];                 // distance rolled along the wheel's direction
    float a = steerCmd[i] * DEG_TO_RAD;
    float wx = d[i] * cosf(a), wy = d[i] * sinf(a);       // that roll, in the body frame
    dx += wx / NUM_WHEELS;
    dy += wy / NUM_WHEELS;
    num += WHEEL_X[i] * wy - WHEEL_Y[i] * wx;             // rotation part (least squares)
    den += WHEEL_X[i] * WHEEL_X[i] + WHEEL_Y[i] * WHEEL_Y[i];
  }
  dThetaWheels = num / den;
#endif

  // ---- gyro (heading) + accelerometer (tilt) ----
  float dTheta = dThetaWheels;
  if (gyroOk) {
    float ax, ay, az, gz;
    if (mpuRead(ax, ay, az, gz)) {
      if (still) {
        gyroBias = 0.995f * gyroBias + 0.005f * gz;      // keep re-learning the bias while parked
        dTheta = 0;
      } else {
        dTheta = GYRO_SIGN * (gz - gyroBias) * DEG_TO_RAD * dt;   // gyro is much better than slipping tyres
      }
      float roll  = atan2f(ay, az) * RAD_TO_DEG;
      float pitch = atan2f(-ax, sqrtf(ay * ay + az * az)) * RAD_TO_DEG;
      rollDeg  = 0.9f * rollDeg  + 0.1f * roll;          // smooth out bumps and vibration
      pitchDeg = 0.9f * pitchDeg + 0.1f * pitch;
      float n = sqrtf(ax * ax + ay * ay + az * az);
      float t = n > 0.2f ? acosf(constrain(az / n, -1.0f, 1.0f)) * RAD_TO_DEG : 0;
      tiltDeg = 0.9f * tiltDeg + 0.1f * t;
      if (tiltDeg > TILT_STOP_DEG) tiltAlarm = true;
      else if (tiltDeg < TILT_CLEAR_DEG) tiltAlarm = false;
    }
  }

  // ---- body move -> world position (use the heading half-way through the tick) ----
  float mid = heading + dTheta / 2.0f;
  float c0 = cosf(mid), s0 = sinf(mid);
  poseX += dx * c0 - dy * s0;
  poseY += dx * s0 + dy * c0;
  heading = wrapPi(heading + dTheta);
  travelled += sqrtf(dx * dx + dy * dy);
}

void setHomeHere() { poseX = 0; poseY = 0; heading = 0; }
