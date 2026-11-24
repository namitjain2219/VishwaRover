// ===== Safety state: CLEAR / SLOW / STOP / FAULT =====
#pragma once

enum Safety { CLEAR, SLOW, STOP, FAULT };
Safety safety = FAULT;       // start blocked until the sensor proves it works
const char* safetyName[] = {"CLEAR", "SLOW", "STOP", "FAULT"};

void updateSafety() {
  if (missCount >= MAX_MISSES || rawCount == 0) { safety = FAULT; return; }

  float d = distanceCm;
  if (safety == STOP || safety == FAULT) {
    // hysteresis: need a little extra room before we let it go forward again
    if (d < STOP_CM + HYSTERESIS_CM) { safety = STOP; return; }
  } else if (d < STOP_CM) { safety = STOP; return; }

  safety = (d < SLOW_CM) ? SLOW : CLEAR;
}

bool forwardBlocked() { return safety == STOP || safety == FAULT; }

// How much FORWARD speed is allowed right now (0.0 - 1.0)
float forwardScale() {
  switch (safety) {
    case CLEAR: return 1.0f;
    case SLOW: {
      float f = (distanceCm - STOP_CM) / float(SLOW_CM - STOP_CM);  // 0 at STOP edge, 1 at SLOW edge
      f = constrain(f, 0.0f, 1.0f);
      return SLOW_MIN_SCALE + (1.0f - SLOW_MIN_SCALE) * f;
    }
    default: return 0.0f;    // STOP or FAULT: no forward at all
  }
}
