// ===== Position tracking: wheel encoders + MPU6050 gyro =====
// The rover keeps track of where it is compared to HOME (where it was switched on
// or where the "Z" command was sent):   x, y in metres, heading in radians (left = +).
#pragma once
#include <Wire.h>

float wrapPi(float a) {               // keep an angle between -180 and +180 degrees
  while (a >  PI) a -= 2 * PI;
  while (a < -PI) a += 2 * PI;
  return a;
}

float poseX = 0, poseY = 0;           // metres from home
float heading = 0;                    // radians, 0 = direction it faced at home, + = turned left
float travelled = 0;                  // total distance driven (m), used for detours
bool  gyroOk = false;
float gyroBias = 0;                   // gyro reading when perfectly still (deg/s)

bool positionKnown() { return ENCODERS_ENABLED; }
bool headingKnown()  { return ENCODERS_ENABLED || gyroOk; }
float homeDistance() { return sqrtf(poseX * poseX + poseY * poseY); }

// ---------- Encoders (interrupts count the slots) ----------
volatile uint32_t encCountL = 0, encCountR = 0;
volatile uint32_t encLastUsL = 0, encLastUsR = 0;
uint32_t lastCountL = 0, lastCountR = 0;
uint32_t pulseSeenMsL = 0, pulseSeenMsR = 0;   // last time each wheel actually turned
int lastDirL = 1, lastDirR = 1;                // LM393 can't tell direction -> use motor command

void IRAM_ATTR onEncLeft()  { uint32_t t = micros(); if (t - encLastUsL > ENC_DEBOUNCE_US) { encCountL = encCountL + 1; encLastUsL = t; } }
void IRAM_ATTR onEncRight() { uint32_t t = micros(); if (t - encLastUsR > ENC_DEBOUNCE_US) { encCountR = encCountR + 1; encLastUsR = t; } }

const float M_PER_PULSE = PI * WHEEL_DIAMETER_M / ENC_PULSES_PER_REV;

// ---------- MPU6050 (direct I2C, no library needed) ----------
bool mpuWrite(uint8_t reg, uint8_t val) {
  Wire.beginTransmission(MPU_ADDR);
  Wire.write(reg);
  Wire.write(val);
  return Wire.endTransmission() == 0;
}

bool mpuReadGyroZ(float &dps) {            // rotation speed around the vertical axis
  Wire.beginTransmission(MPU_ADDR);
  Wire.write(0x47);                        // GYRO_ZOUT_H
  if (Wire.endTransmission(false) != 0) return false;
  if (Wire.requestFrom((uint8_t)MPU_ADDR, (uint8_t)2) != 2) return false;
  int16_t raw = (int16_t)((Wire.read() << 8) | Wire.read());
  dps = raw / 131.0f;                      // +-250 deg/s range -> 131 per deg/s
  return true;
}

void odometrySetup() {
#if ENCODERS_ENABLED
  pinMode(PIN_ENC_LEFT, INPUT);
  pinMode(PIN_ENC_RIGHT, INPUT);
  attachInterrupt(digitalPinToInterrupt(PIN_ENC_LEFT), onEncLeft, RISING);
  attachInterrupt(digitalPinToInterrupt(PIN_ENC_RIGHT), onEncRight, RISING);
#endif
#if GYRO_ENABLED
  Wire.begin(PIN_SDA, PIN_SCL);
  Wire.setClock(400000);
  gyroOk = mpuWrite(0x6B, 0x00)            // wake up
        && mpuWrite(0x1A, 0x03)            // low-pass filter ~44 Hz (less vibration noise)
        && mpuWrite(0x1B, 0x00);           // +-250 deg/s
  if (gyroOk) {
    delay(100);
    float sum = 0;                         // measure the bias while the rover is still
    for (int i = 0; i < GYRO_CAL_SAMPLES; i++) {
      float g;
      if (!mpuReadGyroZ(g)) { gyroOk = false; break; }
      sum += g;
      delay(3);
    }
    if (gyroOk) gyroBias = sum / GYRO_CAL_SAMPLES;
  }
#endif
}

uint32_t lastOdoUs = 0;
uint32_t lastMovingMs = 0;                 // last time any motor was powered

// Call every control tick. outL/outR = what the motors got last tick (for direction).
void odometryUpdate(uint32_t nowMs, int outL, int outR) {
  uint32_t nowUs = micros();
  float dt = (nowUs - lastOdoUs) / 1e6f;
  lastOdoUs = nowUs;
  if (dt <= 0 || dt > 0.2f) dt = CONTROL_TICK_MS / 1000.0f;

  if (outL != 0) lastDirL = outL > 0 ? 1 : -1;
  if (outR != 0) lastDirR = outR > 0 ? 1 : -1;
  if (outL != 0 || outR != 0) lastMovingMs = nowMs;
  bool still = (nowMs - lastMovingMs) > 1000;   // motors off for 1 s

  float dL = 0, dR = 0;
#if ENCODERS_ENABLED
  noInterrupts();
  uint32_t cL = encCountL, cR = encCountR;
  interrupts();
  uint32_t pL = cL - lastCountL, pR = cR - lastCountR;
  lastCountL = cL; lastCountR = cR;
  if (pL) pulseSeenMsL = nowMs;
  if (pR) pulseSeenMsR = nowMs;
  dL = pL * M_PER_PULSE * lastDirL;
  dR = pR * M_PER_PULSE * lastDirR;
#endif

  float dCenter = (dL + dR) / 2.0f;
  float dTheta = (dR - dL) / TRACK_WIDTH_M;     // heading change from wheels (slips on skid-steer)
  if (gyroOk) {
    float gz;
    if (mpuReadGyroZ(gz)) {
      if (still) {
        gyroBias = 0.995f * gyroBias + 0.005f * gz;  // keep re-learning the bias while parked
        dTheta = 0;
      } else {
        dTheta = GYRO_SIGN * (gz - gyroBias) * DEG_TO_RAD * dt;   // gyro is much better for turns
      }
    }
  }

  float mid = heading + dTheta / 2.0f;
  poseX += dCenter * cosf(mid);
  poseY += dCenter * sinf(mid);
  heading = wrapPi(heading + dTheta);
  travelled += fabsf(dCenter);
}

void setHomeHere() { poseX = 0; poseY = 0; heading = 0; }
