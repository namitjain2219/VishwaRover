// ===== Distance rolled, from ONE Hall sensor + ONE magnet on ONE wheel =====
// One pulse = one full wheel turn (~20 cm), far too coarse alone for "drive 30 cm". So:
//   between pulses   distance is ESTIMATED from the motor power
//   at every pulse   the estimate is corrected to the true one full turn
//   over time        the "power -> speed" guess is re-learnt from the pulses
// If no pulse comes, the estimate stops after one full turn, so it can never run away.
// Left and right motors share the same guess; only the sensed side is really measured.
#pragma once

const float M_PER_PULSE = PI * WHEEL_DIAMETER_M;   // 1 magnet -> 1 pulse per wheel turn

float speedScale = 1.0f;         // learnt correction of EST_FULL_MPS
bool  speedLearnt = false;       // true after the first full turn measured between two pulses
bool  pulseAnchored = false;     // false until the first pulse (magnet position unknown at power-on)
bool  rollReversed = false;      // direction changed since the last pulse
int   rollDir = 1;               // last commanded direction of the sensed side (the sensor can't tell)
float rollSensed = 0;            // estimated roll since the last pulse (m, signed, max one turn)
float rollOther = 0;             // same for the other side
float rollNoPulse = 0;           // roll expected since the last pulse, NOT limited (stuck check)

// One control tick. outS / outO = motor commands (-255..255) of the sensed / other side.
// Gives the distance each side rolled in this tick (m, + = towards where the wheels point).
void wheelRoll(int outS, int outO, uint32_t pulses, float dt, float &dS, float &dO) {
  if (outS != 0) {
    int dir = outS > 0 ? 1 : -1;
    if (dir != rollDir) {
      rollDir = dir;
      rollNoPulse = 0;
      if (rollSensed != 0) rollReversed = true;
    }
  }

  // Stopped after a full turn's worth of driving without a pulse (battery off, wheel blocked): the
  // magnet position is unknown now. Start fresh, or the next move would not be counted until the
  // first pulse and go too far (27 Dec: "D 30" went on for 6.4 s instead of 4).
  if (outS == 0 && fabsf(rollSensed) > 0.99f * M_PER_PULSE) {
    pulseAnchored = false;
    rollReversed = false;
    rollSensed = rollOther = 0;
  }

  // ---- estimate from the motor power, limited to one turn since the last pulse ----
  dS = EST_FULL_MPS * speedScale * outS / 255.0f * dt;
  dO = EST_FULL_MPS * speedScale * outO / 255.0f * dt;
  rollNoPulse += fabsf(dS);
  if (dS != 0) {
    float allowed = constrain(rollSensed + dS, -M_PER_PULSE, M_PER_PULSE) - rollSensed;
    dO *= allowed / dS;
    dS = allowed;
  }
  rollSensed += dS;
  rollOther += dO;
  if (pulses == 0) return;

  // ---- the magnet passed: the wheel is a whole number of turns from the last pulse ----
  if (pulseAnchored) {
    float truth = rollReversed ? M_PER_PULSE * roundf(rollSensed / M_PER_PULSE)   // may be 0: same magnet, going back
                               : M_PER_PULSE * rollDir * (float)pulses;
    float fix = truth - rollSensed;
    if (!rollReversed && fabsf(rollSensed) > 0.1f * M_PER_PULSE) {
      dO += rollOther * (constrain(truth / rollSensed, 0.3f, 3.0f) - 1.0f);        // same % error on the other side
      float wrong = M_PER_PULSE * (float)pulses / rollNoPulse;                     // > 1 = faster than we guessed
      speedScale = constrain(speedScale * (1.0f + SPEED_LEARN * (wrong - 1.0f)), 0.3f, 3.0f);
      speedLearnt = true;
    } else {
      dO += fix;                                                                   // pushed by hand / reversing: assume straight
    }
    dS += fix;
  }
  pulseAnchored = true;
  rollReversed = false;
  rollSensed = rollOther = rollNoPulse = 0;
}

// Pushing hard, but the magnet is overdue -> the sensed wheel is not turning
// (or the sensor is unplugged). The other 3 wheels can NOT be checked.
bool wheelStuck(int outS) {
  return abs(outS) >= STALL_PWM && rollNoPulse > (speedLearnt ? STALL_TURNS : STALL_TURNS_FIRST) * M_PER_PULSE;
}
