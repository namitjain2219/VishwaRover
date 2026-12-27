// ===== Position tracking: 1 Hall sensor + steering angles + gyro =====
// The rover keeps track of where it is compared to HOME (where it was switched on
// or where the "Z" command was sent):   x, y in metres, heading in radians (left = +).
// Each wheel rolls in the direction it is steered, so the rover can move sideways:
// the wheels give a body-frame move (dx forwards, dy left, dTheta).
// The motion sensor is found by itself at power-on:
//   MPU6050   gyro -> real heading, accelerometer -> tilt
//   ADXL345   tilt only; heading is then ESTIMATED from the wheels (slip is not noticed)
#pragma once
#include "soft_i2c.h"

float wrapPi(float a) {               // keep an angle between -180 and +180 degrees
  while (a >  PI) a -= 2 * PI;
  while (a < -PI) a += 2 * PI;
  return a;
}

float poseX = 0, poseY = 0;           // metres from home
float heading = 0;                    // radians, 0 = direction it faced at home, + = turned left
float travelled = 0;                  // total distance driven (m), used for measured moves + detours
bool  accelOk = false;                // motion sensor found (tilt works)
bool  gyroOk = false;                 // it is an MPU6050 and its gyro is calibrated (real heading)
bool  isMpu = false;
float gyroBias = 0;                   // gyro reading when perfectly still (deg/s)
float gyroSmooth = 0;                 // slow average, to notice "not moving"
uint8_t accelAddr = 0;
float rollDeg = 0, pitchDeg = 0;      // + roll = left side up, + pitch = nose up (smoothed)
float tiltDeg = 0;                    // total tilt from level, any direction
bool  tiltAlarm = false;              // tilted more than TILT_STOP_DEG (clears below TILT_CLEAR_DEG)

bool positionKnown() { return ENCODERS_ENABLED; }
bool headingKnown()  { return ENCODERS_ENABLED || gyroOk; }
float homeDistance() { return sqrtf(poseX * poseX + poseY * poseY); }

// ---------- Hall sensor (sampled, counts the magnet passing) ----------
// Motor noise makes the signal flicker thousands of times per second, so single changes mean
// nothing. Every loop() reads the pin once; every 5 ms we look at the share of HIGH readings:
//   mostly high = the magnet is there. One pass is over after HALL_GAP_MS without the magnet.
uint32_t hallCount = 0;
uint32_t lastHallCount = 0;
uint32_t hallBinMs = 0, hallSeenMs = 0;
uint16_t hallReads = 0, hallHighs = 0;
bool     hallMagnet = false;
bool     hallLogOn = false;            // "W1" command: print the share whenever it changes
int      hallLogLast = -1;

void hallUpdate(uint32_t nowMs) {
  hallReads++;
  if (digitalRead(PIN_HALL)) hallHighs++;
  if (nowMs - hallBinMs < 5) return;
  hallBinMs = nowMs;
  int share = 100L * hallHighs / hallReads;              // % of the last 5 ms that was HIGH
  hallReads = hallHighs = 0;
  if (share >= HALL_ON_PERCENT) {
    if (!hallMagnet) { hallMagnet = true; hallCount++; }
    hallSeenMs = nowMs;
  } else if (hallMagnet && nowMs - hallSeenMs > HALL_GAP_MS) hallMagnet = false;
  if (hallLogOn && share != hallLogLast) {
    Serial.printf("h,%lu,%d\n", (unsigned long)nowMs, share);
    hallLogLast = share;
  }
}

// ---------- MPU6050 or ADXL345 (direct I2C, no library needed) ----------
bool accelWrite(uint8_t reg, uint8_t val) { return i2cWriteReg(accelAddr, reg, val); }
bool accelReadBytes(uint8_t reg, uint8_t *buf, uint8_t n) { return i2cReadRegs(accelAddr, reg, buf, n); }

bool accelRead(float &ax, float &ay, float &az, float &gzDps) {   // g, and deg/s around the vertical
  gzDps = 0;
  if (isMpu) {
    uint8_t m[14];
    if (!accelReadBytes(0x3B, m, 14)) return false;      // accel X Y Z, temperature, gyro X Y Z: high byte first
    ax = (int16_t)((m[0] << 8) | m[1]) / 16384.0f;       // +-2 g range
    ay = (int16_t)((m[2] << 8) | m[3]) / 16384.0f;
    az = (int16_t)((m[4] << 8) | m[5]) / 16384.0f * ACCEL_Z_SIGN;
    gzDps = GYRO_SIGN * (int16_t)((m[12] << 8) | m[13]) / 131.0f;   // +-250 deg/s range
    float size = ax * ax + ay * ay + az * az;
    return size > 0.04f && size < 9.0f;                  // 0.2-3 g: anything else is a disturbed read
  }
  uint8_t b[6];
  if (!accelReadBytes(0x32, b, 6)) return false;         // X, Y, Z: low byte first
  ax = (int16_t)(b[0] | (b[1] << 8)) / 256.0f;           // full resolution -> 256 per g
  ay = (int16_t)(b[2] | (b[3] << 8)) / 256.0f;
  az = (int16_t)(b[4] | (b[5] << 8)) / 256.0f * ACCEL_Z_SIGN;
  return true;
}

// Look for the motion sensor on these two pins and start it. Prints every I2C device that answers.
bool accelFind(int sda, int scl) {
  pinMode(sda, INPUT_PULLUP);
  pinMode(scl, INPUT_PULLUP);
  delay(2);
  Serial.printf("# I2C SDA=%d SCL=%d: idle levels %d %d (both should be 1), devices:",
                sda, scl, digitalRead(sda), digitalRead(scl));
  i2cBegin(sda, scl);
  for (uint8_t a = 0x08; a < 0x78; a++) {
    if (i2cPresent(a)) Serial.printf(" 0x%02X", a);
  }
  Serial.println();
  const uint8_t mpuAddresses[2] = {0x68, 0x69};          // depends on the board's AD0 pin
  for (int i = 0; i < 2; i++) {
    accelAddr = mpuAddresses[i];
    uint8_t id = 0;
    if (!accelReadBytes(0x75, &id, 1)) continue;
    Serial.printf("# device 0x%02X has ID 0x%02X (0x68 = MPU6050, 0x74 = MPU6515)\n", accelAddr, id);
    // MPU6050, 6500, 9250, 9255, 6515: same registers for everything used here
    if ((id == 0x68 || id == 0x70 || id == 0x71 || id == 0x73 || id == 0x74)
        && accelWrite(0x6B, 0x00)                        // wake up
        && accelWrite(0x1A, 0x03)                        // low-pass filter ~44 Hz (less vibration noise)
        && accelWrite(0x1B, 0x00)                        // gyro +-250 deg/s
        && accelWrite(0x1C, 0x00)) { isMpu = true; return true; }   // accel +-2 g
  }
  const uint8_t addresses[2] = {0x53, 0x1D};             // ADXL345: depends on its SDO pin
  for (int i = 0; i < 2; i++) {
    accelAddr = addresses[i];
    uint8_t id = 0;
    if (accelReadBytes(0x00, &id, 1) && id == 0xE5       // "I am an ADXL345"
        && accelWrite(0x31, 0x08)                        // full resolution, +-2 g
        && accelWrite(0x2C, 0x0A)                        // 100 readings per second
        && accelWrite(0x2D, 0x08)) return true;          // start measuring
  }
  return false;
}

uint32_t accelErrors = 0;             // failed reads since power-on (telemetry); the next tick tries again

void odometrySetup() {
#if ENCODERS_ENABLED
  pinMode(PIN_HALL, INPUT);
#endif
  accelOk = accelFind(PIN_SDA, PIN_SCL);
  if (!accelOk) {
    accelOk = accelFind(PIN_SCL, PIN_SDA);               // the two wires may be swapped
    if (accelOk) Serial.println("# tilt sensor: SDA and SCL wires are swapped (works anyway)");
  }
  if (isMpu) {                                           // measure the gyro's zero while the rover is still
    delay(100);
    float ax, ay, az, g, sum = 0, lo = 1e6, hi = -1e6, gravity = 0;
    int good = 0;
    for (int i = 0; i < GYRO_CAL_SAMPLES; i++, delay(3)) {
      if (!accelRead(ax, ay, az, g)) continue;           // a disturbed read: just skip it
      good++;
      sum += g; lo = min(lo, g); hi = max(hi, g);
      gravity += sqrtf(ax * ax + ay * ay + az * az);
    }
    gyroOk = good >= GYRO_CAL_SAMPLES / 4;
    if (good) Serial.printf("# %d of %d readings good, gravity %.2f g (should be about 1.00), gyro zero %.2f deg/s\n",
                            good, GYRO_CAL_SAMPLES, gravity / good, sum / good);
    if (gyroOk && hi - lo < 5.0f) gyroBias = gyroSmooth = sum / good;
    else if (gyroOk) Serial.println("# gyro: rover was MOVED during start-up - keep it still for 10 s");   // re-learnt while parked
  }
}

uint32_t lastOdoUs = 0;
uint32_t lastMovingMs = 0;                 // last time any motor was powered

// Call every control tick. Uses what motors.h sent last tick (outLeft, outRight, steerCmd).
void odometryUpdate(uint32_t nowMs) {
  uint32_t nowUs = micros();
  float dt = (nowUs - lastOdoUs) / 1e6f;
  lastOdoUs = nowUs;
  if (dt <= 0 || dt > 0.2f) dt = CONTROL_TICK_MS / 1000.0f;

  // ---- wheels -> body-frame move ----
  float dx = 0, dy = 0, dTheta = 0;
#if ENCODERS_ENABLED
  uint32_t pulses = hallCount - lastHallCount;
  lastHallCount = hallCount;
  float d[2];                                            // left, right pair: distance rolled
  const int sensed = HALL_ON_LEFT ? 0 : 1, other = 1 - sensed;
  wheelRoll(HALL_ON_LEFT ? outLeft : outRight, HALL_ON_LEFT ? outRight : outLeft, pulses, dt, d[sensed], d[other]);
  float num = 0, den = 0;
  for (int i = 0; i < NUM_WHEELS; i++) {
    float a = steerCmd[i] * DEG_TO_RAD;
    float wx = d[i % 2] * cosf(a), wy = d[i % 2] * sinf(a);   // that roll, in the body frame
    dx += wx / NUM_WHEELS;
    dy += wy / NUM_WHEELS;
    num += WHEEL_X[i] * wy - WHEEL_Y[i] * wx;             // rotation part (least squares)
    den += WHEEL_X[i] * WHEEL_X[i] + WHEEL_Y[i] * WHEEL_Y[i];
  }
  dTheta = num / den;
  float step = sqrtf(dx * dx + dy * dy);
  travelled += d[sensed] * rollDir < 0 ? -step : step;    // a correction may take a little distance back
#endif

  // ---- gyro (heading) + accelerometer (tilt) ----
  if (outLeft != 0 || outRight != 0) lastMovingMs = nowMs;
  float ax, ay, az, gz;
  bool readOk = accelOk && accelRead(ax, ay, az, gz);
  if (accelOk && !readOk) accelErrors++;
  if (readOk) {
    if (gyroOk) {                                        // much better than guessing from the wheels
      gyroSmooth = 0.95f * gyroSmooth + 0.05f * gz;
      bool parked = nowMs - lastMovingMs > 1000 && fabsf(gz - gyroSmooth) < 1.5f && fabsf(gyroSmooth) < 10.0f;
      if (parked) gyroBias = 0.995f * gyroBias + 0.005f * gz;   // keep re-learning the zero
      dTheta = parked ? 0 : (gz - gyroBias) * DEG_TO_RAD * dt;
    }
    float fwd = ACCEL_FORWARD, left = ACCEL_LEFT;            // how the sensor is turned on the PCB: config.h
    float roll  = atan2f(left, az) * RAD_TO_DEG;
    float pitch = atan2f(fwd, sqrtf(left * left + az * az)) * RAD_TO_DEG;
    rollDeg  = 0.9f * rollDeg  + 0.1f * roll;            // smooth out bumps and vibration
    pitchDeg = 0.9f * pitchDeg + 0.1f * pitch;
    float n = sqrtf(ax * ax + ay * ay + az * az);
    float t = n > 0.2f ? acosf(constrain(az / n, -1.0f, 1.0f)) * RAD_TO_DEG : 0;
    tiltDeg = 0.9f * tiltDeg + 0.1f * t;
    if (tiltDeg > TILT_STOP_DEG) tiltAlarm = true;
    else if (tiltDeg < TILT_CLEAR_DEG) tiltAlarm = false;
  }

  // ---- body move -> world position (use the heading half-way through the tick) ----
  float mid = heading + dTheta / 2.0f;
  float c0 = cosf(mid), s0 = sinf(mid);
  poseX += dx * c0 - dy * s0;
  poseY += dx * s0 + dy * c0;
  heading = wrapPi(heading + dTheta);
}

void setHomeHere() { poseX = 0; poseY = 0; heading = 0; }
