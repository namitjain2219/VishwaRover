// ===== Vishwa Rover ESP32 settings =====
// Chassis: 4-wheel drive + 4-wheel steering (see 03_Component Selection/Vishwa_Rover_Chassis_Design.html).
// Pin numbers are a PROPOSAL - confirm with Member 2 (ESP32 + 2x DRV8833 wiring)
// and Member 5 (encoders + MPU6050) before soldering. Every usable pin is taken except 0 and 12.
// GPIO 34-39 are input-only (fine for encoders).
#pragma once

// ---------- HC-SR04 ultrasonic (front) ----------
#define PIN_US_TRIG      18   // ESP32 -> TRIG (3.3 V is enough to trigger)
#define PIN_US_ECHO      19   // ECHO -> 1k/2k VOLTAGE DIVIDER -> ESP32 (5 V would damage it)

// ---------- Chassis: 4-wheel drive + 4-wheel steering ----------
// Four identical wheel modules at the corners of a square. Each module =
// 1 dual-shaft 100 RPM BO motor (3-12 V, 0.35 kg.cm, 5.5 mm Double-D shaft) + 1 MG90S steering servo
// + 1 LM393 slot encoder (5 mm slot; disc on the motor's rear shaft).
// Part sizes and sources: 03_Component Selection/Part_Dimensions.md
// Wheel order everywhere in the code: 0 = FL, 1 = FR, 2 = RL, 3 = RR.
#define WHEELBASE_M       0.180f // front axle to rear axle (wheel centres) - design value, MEASURE on the built rover
#define TRACK_WIDTH_M     0.180f // left wheel centre to right wheel centre - design value, MEASURE on the built rover
#define WHEEL_DIAMETER_M  0.065f // Robu 65 mm wheel (65 x 27-28 mm). Fine-tune with the roll test:
                                 // roll 10 turns on a tape, diameter = distance / 10 / 3.1416
// Top speed at 100 RPM: 100 x 3.1416 x 0.065 / 60 = ~0.34 m/s (no load; less on the floor)

// ---------- 2x DRV8833 motor drivers (2 pins per motor, both PWM) ----------
// DRV 1 drives the front pair, DRV 2 the rear pair. Their SLP/EEP pin is tied HIGH.
// VM comes straight from the battery (after the fuse), so motor PWM is capped below.
#define PIN_FL_IN1       25
#define PIN_FL_IN2       26
#define PIN_FR_IN1       27
#define PIN_FR_IN2       14
#define PIN_RL_IN1       32
#define PIN_RL_IN2       33
#define PIN_RR_IN1        4
#define PIN_RR_IN2       13
// Set to 1 if a wheel spins the wrong way (easier than re-wiring)
#define INVERT_FL         0
#define INVERT_FR         0
#define INVERT_RL         0
#define INVERT_RR         0
#define MOTOR_MAX_PWM   255   // full duty: the 3-12 V BO motors take the whole 2S battery (8.4 V max).
                              // Set back to 180 (~6 V) if you ever fit 3-6 V TT motors instead.

// ---------- 4x MG90S steering servos (powered from the XL4015 set to 6.0 V) ----------
// MG90S: 4.8-6.6 V, 1.8-2.2 kg.cm, 0.1 s / 60 deg, 13.4 g.
// GPIO 5 and 15 are boot-strapping pins: fine for servo signals (servos don't pull them),
// but the wheels may twitch once at power-on.
#define PIN_SERVO_FL      5
#define PIN_SERVO_FR     16
#define PIN_SERVO_RL     17
#define PIN_SERVO_RR     15
#define SERVO_MIN_US    500   // pulse for -90 deg   (MG90S: 500-2500 us for ~180 deg)
#define SERVO_MAX_US   2500   // pulse for +90 deg
// Trim (deg) so each wheel points EXACTLY straight at "0". Find with the "K" command.
#define TRIM_FL         0.0f
#define TRIM_FR         0.0f
#define TRIM_RL         0.0f
#define TRIM_RR         0.0f
// +1 / -1: flip if a wheel steers the wrong way ("+" must turn the wheel's front to the LEFT)
#define SERVO_DIR_FL      1
#define SERVO_DIR_FR      1
#define SERVO_DIR_RL      1
#define SERVO_DIR_RR      1
#define STEER_MAX_DEG    90.0f  // servo range is +-90 deg
#define STEER_SLEW_DEG   12.0f  // max steering change per control tick (spreads servo current peaks)
#define STEER_HOLD_DEG   15.0f  // a wheel this far from its target -> motors wait (don't drag the tyre)
#define STEER_SETTLE_MS  120    // extra wait after a big steering change before driving

// ---------- Wheel encoders (LM393 slot sensors on each motor's rear shaft) ----------
// The sensor and disc ride on the steering module: leave a loose wire loop for +-90 deg.
#define ENCODERS_ENABLED   1     // 0 = not fitted yet (no position, no stuck detection)
#define PIN_ENC_FL        34     // power the LM393 from 3.3 V, or level-shift its output
#define PIN_ENC_FR        35
#define PIN_ENC_RL        39
#define PIN_ENC_RR        23
#define ENC_PULSES_PER_REV 20    // slots in the encoder disc (common 20-slot disc) - COUNT YOURS
                                 // 20 slots on a 65 mm wheel = ~1.02 cm travelled per pulse
#define ENC_DEBOUNCE_US   2000   // ignore pulses closer than this (noise)

// ---------- MPU6050 gyro (Member 5) ----------
#define GYRO_ENABLED      1      // 0 = not fitted yet (heading from encoders only)
#define PIN_SDA           21
#define PIN_SCL           22
#define MPU_ADDR          0x68
#define GYRO_SIGN         1      // set to -1 if turning LEFT makes heading go DOWN
#define GYRO_CAL_SAMPLES  300    // keep the rover STILL for ~1 s after power-on

// ---------- Tilt safety (MPU6050 accelerometer, rough ground) ----------
#define TILT_STOP_DEG    25.0f   // rover tilted more than this -> autonomy parks, human speed limited
#define TILT_CLEAR_DEG   20.0f   // back under this -> tilt alarm clears
#define TILT_HUMAN_MAX_PWM 100   // a human may still drive slowly (e.g. back down the slope)
#define ACCEL_Z_SIGN       1     // -1 if the MPU6050 is mounted upside down

// ---------- Safety zones (cm) ----------
#define STOP_CM          20   // closer than this -> forward motion blocked
#define SLOW_CM          45   // between STOP and SLOW -> forward speed reduced
#define HYSTERESIS_CM     5   // must reach STOP_CM + this before forward is allowed again
#define MAX_RANGE_CM    400   // HC-SR04 limit; "nothing in front" is reported as this
#define SLOW_MIN_SCALE  0.35f // speed factor right at the STOP edge of the slow zone

// ---------- Ultrasonic timing ----------
#define PING_INTERVAL_MS 60   // datasheet: >= 60 ms between pings (avoids old echoes)
#define ECHO_MAX_US   25000   // echo longer than this (~4.3 m) = nothing in range
#define MAX_MISSES        3   // this many pings with no echo at all -> SENSOR FAULT

// ---------- Motor behaviour ----------
#define PWM_FREQ_HZ   20000   // 20 kHz = silent motors
#define PWM_BITS          8   // duty 0-255
#define RAMP_STEP        15   // max PWM change per control tick (smooth start, protects battery)
#define CONTROL_TICK_MS  20   // motor update rate = 50 Hz

// ---------- Sideways (crab) moves: the ultrasonic sensor only looks FORWARD ----------
#define CRAB_MAX_PWM    120     // sideways speed limit (blind direction) - human only, never autonomy

// ---------- Turn by X degrees (spin about the centre, arc, orbit) ----------
#define TURN_MIN_PWM     95     // slowest spin that still moves the rover - TUNE on the floor
#define TURN_MAX_PWM    140
#define TURN_KP         3.0f    // PWM per degree of remaining error
#define TURN_TOL_DEG    3.0f    // "close enough"
#define TURN_TIMEOUT_MS 6000    // give up (and report) if the turn takes longer
#define ARC_MAX_PWM     140     // fastest wheel during an arc / orbit move
#define ARC_TIMEOUT_MS 20000    // arcs and orbits travel further, so allow longer

// ---------- Stuck detection (needs encoders) ----------
#define STALL_PWM        90     // only check when a motor is pushed at least this hard
#define STALL_MS        800     // pushing but no encoder pulse for this long = STUCK
#define STALL_PAUSE_MS 1000     // motors rest this long after a stall (protects them)

// ---------- Autonomy (no human control) ----------
#define AUTO_IDLE_MS    15000   // no human command for 15 s -> autonomy (only if ARMED)
#define LINK_TIMEOUT_MS  1500   // no message at all from the laptop this long = link lost
#define AUTO_MAX_PWM      140   // speed limit whenever a human is NOT driving
#define GEOFENCE_M      10.0f   // explore radius around home; outside -> return home
#define EXPLORE_MAX_MS 300000   // explore at most 5 min, then return home
#define CRUMB_SPACING_M  0.5f   // drop a "breadcrumb" every 0.5 m travelled
#define CRUMB_LOOP_CUT_M 0.4f   // back near an old crumb -> forget the loop in between
#define MAX_CRUMBS        300
#define ARRIVE_M        0.25f   // "reached the crumb / home"
#define HOME_KP          2.0f   // steering PWM per degree while driving home
#define BLOCKED_WAIT_MS  3000   // blocked on the way home: wait (maybe a person) before detour
#define MAX_DETOURS         4   // after this many failed detours -> park and ask for help

// ---------- Communication ----------
#define SERIAL_BAUD   115200
#define UDP_PORT        4210
#define CMD_TIMEOUT_MS   500  // drive command older than this -> motors stop (watchdog)
#define TELEMETRY_MS     100  // send status to laptop 10x per second

// ---------- Drive straight by distance ("D 30" = 30 cm, for stop-and-shoot mapping) ----------
#define DRIVE_PWM         120   // cruising speed for a measured move
#define DRIVE_MIN_PWM      80   // slowest speed near the end (must still move - TUNE)
#define HEADING_KP       4.0f   // steering PWM per degree off the starting heading (gyro holds it straight)
#define DRIVE_TOL_M     0.02f   // stop within 2 cm of the target distance
#define DRIVE_TIMEOUT_MS 10000

// ---------- Camera sync LED (measures the time gap between the 2 Wi-Fi cameras) ----------
#define PIN_SYNC_LED        2   // on-board LED of most ESP32 DevKits; add a bright LED facing the cameras
#define SYNC_ON_MS        100
#define SYNC_OFF_MS       400

// ---------- Wi-Fi signal ----------
#define WEAK_RSSI_DBM     -80   // weaker than this for 3 s while exploring -> return home (towards the router)
#define WEAK_RSSI_MS     3000

// ---------- Battery monitor (2S pack, 8.4 V full) - needs a divider, ask Member 2 ----------
#define BATTERY_ENABLED     0   // 1 once fitted: 20k from battery+ to pin, 10k from pin to GND
#define PIN_BATTERY        36   // "VP" pin, ADC1 (works while Wi-Fi is on) - kept free for this
                                // NOTE: reading the ADC on 36 can glitch GPIO 39 (RL encoder) - if RL
                                // counts too much with BATTERY_ENABLED 1, read the battery less often
#define BATT_DIVIDER     3.0f   // (20k + 10k) / 10k  -> 8.4 V shows as 2.8 V
#define BATT_CAL         1.00f  // fine-tune after comparing with a multimeter
#define BATT_LOW_V        6.8f  // warning
#define BATT_CRITICAL_V   6.4f  // for 5 s -> no new exploring, explorer goes home (protects the cells)
