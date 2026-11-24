// ===== Motors (TB6612FNG): speed limit, safety, stuck check, ramp =====
#pragma once

int outLeft = 0, outRight = 0;     // what the motors actually get (-255..255)
uint32_t stallUntilMs = 0;         // motors resting after a stall until this time
uint32_t pushStartMsL = 0, pushStartMsR = 0;
bool pushingL = false, pushingR = false;
int stallEvents = 0;

void pwmSetup(int pin) {
#if ESP_ARDUINO_VERSION_MAJOR >= 3
  ledcAttach(pin, PWM_FREQ_HZ, PWM_BITS);
#else
  static int channel = 0;
  ledcSetup(channel, PWM_FREQ_HZ, PWM_BITS);
  ledcAttachPin(pin, channel);
  channel++;
#endif
}

void pwmWrite(int pin, int duty) {
#if ESP_ARDUINO_VERSION_MAJOR >= 3
  ledcWrite(pin, duty);
#else
  ledcWrite(pin == PIN_PWMA ? 0 : 1, duty);   // channel 0 = A, 1 = B (setup order)
#endif
}

void setMotor(int pwmPin, int in1, int in2, int value, bool invert) {
  if (invert) value = -value;
  if (value > 0)      { digitalWrite(in1, HIGH); digitalWrite(in2, LOW);  }
  else if (value < 0) { digitalWrite(in1, LOW);  digitalWrite(in2, HIGH); }
  else                { digitalWrite(in1, HIGH); digitalWrite(in2, HIGH); } // short brake = stops fast
  pwmWrite(pwmPin, value == 0 ? 0 : abs(value));
}

void motorsSetup() {
  pinMode(PIN_AIN1, OUTPUT); pinMode(PIN_AIN2, OUTPUT);
  pinMode(PIN_BIN1, OUTPUT); pinMode(PIN_BIN2, OUTPUT);
  pinMode(PIN_STBY, OUTPUT);
  pwmSetup(PIN_PWMA);        // order matters for core 2.x: A = channel 0
  pwmSetup(PIN_PWMB);        //                             B = channel 1
  setMotor(PIN_PWMA, PIN_AIN1, PIN_AIN2, 0, false);
  setMotor(PIN_PWMB, PIN_BIN1, PIN_BIN2, 0, false);
  digitalWrite(PIN_STBY, HIGH);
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
bool wheelStuck(int out, bool &pushing, uint32_t &pushStart, uint32_t pulseSeen, uint32_t nowMs) {
  if (abs(out) < STALL_PWM) { pushing = false; return false; }
  if (!pushing) { pushing = true; pushStart = nowMs; }
  uint32_t since = (int32_t)(pulseSeen - pushStart) > 0 ? pulseSeen : pushStart;
  return nowMs - since > STALL_MS;
}

// Final stage for EVERY command (human, planner or return-home):
//   speed limit -> safety (forward only) -> stuck pause -> ramp -> driver
void driveMotors(int L, int R, bool autoLimit, uint32_t nowMs) {
  if (autoLimit) {
    L = constrain(L, -AUTO_MAX_PWM, AUTO_MAX_PWM);
    R = constrain(R, -AUTO_MAX_PWM, AUTO_MAX_PWM);
  }

  float fwd  = (L + R) / 2.0f;              // forward part
  float turn = (L - R) / 2.0f;              // turning part
  if (fwd > 0) fwd *= forwardScale();       // ONLY forward is limited; reverse + turning stay free
  L = constrain((int)(fwd + turn), -255, 255);
  R = constrain((int)(fwd - turn), -255, 255);

  if (isStalled(nowMs)) { L = 0; R = 0; }

  outLeft  = ramp(outLeft,  L);
  outRight = ramp(outRight, R);
  setMotor(PIN_PWMA, PIN_AIN1, PIN_AIN2, outLeft,  INVERT_LEFT);
  setMotor(PIN_PWMB, PIN_BIN1, PIN_BIN2, outRight, INVERT_RIGHT);

#if ENCODERS_ENABLED
  if (!isStalled(nowMs)) {
    bool sL = wheelStuck(outLeft,  pushingL, pushStartMsL, pulseSeenMsL, nowMs);
    bool sR = wheelStuck(outRight, pushingR, pushStartMsR, pulseSeenMsR, nowMs);
    if (sL || sR) {
      stallUntilMs = nowMs + STALL_PAUSE_MS;
      pushingL = pushingR = false;
      stallEvents++;
    }
  }
#endif
}
