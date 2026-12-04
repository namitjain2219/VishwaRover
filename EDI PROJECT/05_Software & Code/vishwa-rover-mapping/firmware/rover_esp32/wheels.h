// ===== The 4 wheel modules: where they are and what they are doing =====
// Shared by odometry.h (reads them) and motors.h (writes them).
// Body frame: x = forwards, y = to the LEFT, angles + = anticlockwise (seen from above).
// Wheel order everywhere: 0 = FL, 1 = FR, 2 = RL, 3 = RR.
#pragma once

#define NUM_WHEELS 4
enum { FL = 0, FR = 1, RL = 2, RR = 3 };
const char* wheelName[NUM_WHEELS] = {"FL", "FR", "RL", "RR"};

// Wheel centre positions (m) relative to the rover centre (the point it spins about)
const float WHEEL_X[NUM_WHEELS] = { WHEELBASE_M / 2,  WHEELBASE_M / 2, -WHEELBASE_M / 2, -WHEELBASE_M / 2 };
const float WHEEL_Y[NUM_WHEELS] = { TRACK_WIDTH_M / 2, -TRACK_WIDTH_M / 2, TRACK_WIDTH_M / 2, -TRACK_WIDTH_M / 2 };
// Distance from the centre to each wheel (all equal on a symmetric chassis)
const float WHEEL_R = sqrtf((WHEELBASE_M / 2) * (WHEELBASE_M / 2) + (TRACK_WIDTH_M / 2) * (TRACK_WIDTH_M / 2));

int   wheelOut[NUM_WHEELS]   = {0, 0, 0, 0};   // drive command each motor gets (-255..255, + = rolls towards where the wheel points)
float steerTarget[NUM_WHEELS] = {0, 0, 0, 0};  // wanted steering angle (deg, + = wheel front turned left)
float steerCmd[NUM_WHEELS]    = {0, 0, 0, 0};  // angle sent to the servo now (slew-limited towards the target)

// Old two-sided view for telemetry + the laptop: the stronger wheel on each side (signed).
// Both 0 = the rover is not moving (record_run.py uses this).
int outLeft = 0, outRight = 0;
