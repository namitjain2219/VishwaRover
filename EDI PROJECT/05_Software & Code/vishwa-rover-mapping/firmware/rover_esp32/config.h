// ===== Vishwa Rover ESP32 settings =====
// Chassis: 4-wheel drive + 4-wheel steering (see 03_Component Selection/Vishwa_Rover_Chassis_Design.html).
// Pins follow the team's PCB (circuit diagram received 26 Dec 2026).
// Free pins: 23 (used below for the LED), 34, 36, 39 (these three are input-only).
#pragma once

// ---------- HC-SR04 ultrasonic (front) ----------
// The PCB wires ECHO (5 V) straight to GPIO 13. The ESP32 datasheet allows only ~3.6 V on a pin:
// a 1k/2k divider in the ECHO wire protects it. The code is the same with or without the divider.
#define PIN_US_TRIG      12   // boot pin: if the ESP32 will not start, unplug the sensor and try again
#define PIN_US_ECHO      13

// ---------- Chassis: 4-wheel drive + 4-wheel steering ----------
// Four identical wheel modules at the corners of a square. Each module =
// 1 dual-shaft 100 RPM BO motor (3-12 V, 0.35 kg.cm, 5.5 mm Double-D shaft) + 1 MG995 steering servo.
// Part sizes and sources: 03_Component Selection/Part_Dimensions.md
// Wheel order everywhere in the code: 0 = FL, 1 = FR, 2 = RL, 3 = RR.
#define WHEELBASE_M       0.180f // front axle to rear axle (wheel centres) - design value, MEASURE on the built rover
#define TRACK_WIDTH_M     0.180f // left wheel centre to right wheel centre - design value, MEASURE on the built rover
#define WHEEL_DIAMETER_M  0.065f // Robu 65 mm wheel (65 x 27-28 mm). Fine-tune with the roll test:
                                 // roll 10 turns on a tape, diameter = distance / 10 / 3.1416
// Top speed at 100 RPM: 100 x 3.1416 x 0.065 / 60 = ~0.34 m/s (no load; less on the floor)

// ---------- Motors: 2 groups (left pair, right pair), 2 pins per group ----------
//   forward  M1 M3 high     backward  M2 M4 high
//   left     M2 M3 high     right     M1 M4 high
// The "high" pin is switched fast (PWM), so the speed can still be controlled.
#define PIN_M1           16   // left pair forwards
#define PIN_M2            4   // left pair backwards
#define PIN_M3            2   // right pair forwards  (boot pin: may twitch at power-on)
#define PIN_M4           15   // right pair backwards (boot pin: may twitch at power-on)
// Set to 1 if a whole side runs the wrong way (easier than re-wiring)
#define INVERT_LEFT       1
#define INVERT_RIGHT      1
// Balance the two sides (the gyro corrects measured moves, not driving by hand). Drive 2 m straight:
// curves LEFT -> lower RIGHT_POWER a little (0.95), curves RIGHT -> lower LEFT_POWER.
#define LEFT_POWER     1.00f
#define RIGHT_POWER    1.00f
#define MOTOR_MAX_PWM   255   // full duty: the 3-12 V BO motors take the whole 2S battery (8.4 V max).
                              // Set back to 180 (~6 V) if you ever fit 3-6 V TT motors instead.

// ---------- 4x MG995 steering servos ----------
// Order seen on the rover (27 Dec): servo 1 = FL, 2 = RL, 3 = RR, 4 = FR (around the rover).
// Check: "K 30 1" ... "K 30 4" must move FL, FR, RL, RR, each with its front edge going LEFT.
#define PIN_SERVO_FL     19   // servo 1
#define PIN_SERVO_FR     17   // servo 4
#define PIN_SERVO_RL     18   // servo 2
#define PIN_SERVO_RR      5   // servo 3 (boot pin: may twitch at power-on)
#define SERVO_MIN_US    500   // pulse for -90 deg. MG995 copies differ: test K 20, K 45, then K 90. If a servo
#define SERVO_MAX_US   2500   // hums or hits its end stop, bring both numbers closer to 1500
// Trim (deg) so each wheel points EXACTLY straight at "0". Find with the "K" command.
#define TRIM_FL          5.0f  // 29 Dec: checked by eye
#define TRIM_FR          8.0f  // 29 Dec: set by eye with "K 8 2"
#define TRIM_RL         -15.0f  // 29 Dec: set by eye with "K -15 3"
#define TRIM_RR          8.0f  // 29 Dec: set by eye with "K 8 4"
// +1 / -1: flip if a wheel steers the wrong way ("+" must turn the wheel's front to the LEFT)
#define SERVO_DIR_FL      -1
#define SERVO_DIR_FR      -1
#define SERVO_DIR_RL      -1
#define SERVO_DIR_RR      -1
#define STEER_MAX_DEG    90.0f  // servo range is +-90 deg
// 29 Dec: turning and exploring made the ESP32 restart (voltage dip) about 1 s after the command: all four
// servos started together. Now they move ONE AT A TIME, slower, and get no pulses while the rover stands still.
#define STEER_SLEW_DEG    3.0f  // steering change per control tick of the ONE servo that is moving (3 = 150 deg/s)
#define STEER_REST_MS    1500   // standing still this long -> servo pulses off (less current). 0 = never
#define STEER_HOLD_DEG   15.0f  // a wheel this far from its target -> motors wait (don't drag the tyre)
#define STEER_SETTLE_MS  200    // extra wait after a big steering change before driving

// ---------- Wheel sensor: 1 Hall sensor + 1 magnet on 1 wheel (see wheel_sensor.h) ----------
#define ENCODERS_ENABLED   1     // 0 = not fitted (no position, no measured moves, no stuck detection)
#define PIN_HALL          35     // input-only, no internal pull-up: a bare sensor needs 10k from output to 3.3 V
#define HALL_ON_LEFT       1     // 1 = magnet on a LEFT wheel, 0 = on a RIGHT wheel  (ours: REAR LEFT)
#define HALL_ON_PERCENT   50     // our sensor goes HIGH at the magnet: there when HIGH for at least this share of 5 ms
#define HALL_GAP_MS       80     // magnet gone this long = that pass is over (one turn takes ~300 ms or more)
#define EST_FULL_MPS     0.13f   // speed at full power ON THE FLOOR. 27 Dec: "D 30" really went 18 cm (tape) when this was 0.20
#define SPEED_LEARN      0.3f    // how quickly the guess follows the measured turns (0-1)

// ---------- Motion sensor: MPU6050 / MPU6515 (tilt + turning) or ADXL345 (tilt only) ----------
// Found by itself at power-on. Labelled "ADXL" on the PCB; the fitted one has ID 0x74 = MPU6515.
#define GYRO_SIGN         1      // set to -1 if turning the rover LEFT makes heading go DOWN
#define GYRO_CAL_SAMPLES  300    // keep the rover STILL for ~1 s after power-on
#define PIN_SDA           21
#define PIN_SCL           22

// ---------- Tilt safety (rough ground) ----------
#define TILT_STOP_DEG    25.0f   // rover tilted more than this -> autonomy parks, human speed limited
#define TILT_CLEAR_DEG   20.0f   // back under this -> tilt alarm clears
#define TILT_HUMAN_MAX_PWM 100   // a human may still drive slowly (e.g. back down the slope)
// The sensor's X points to the rover's RIGHT and its Y to the FRONT (checked by hand 27 Dec 2026:
// left wheels up and front up were swapped before)
#define ACCEL_FORWARD    (ay)
#define ACCEL_LEFT       (-ax)
#define ACCEL_Z_SIGN       1     // -1 if the sensor is mounted upside down

// ---------- Safety zones (cm) ----------
#define STOP_CM          20   // closer than this -> forward motion blocked
#define SLOW_CM          45   // between STOP and SLOW -> forward speed reduced
#define HYSTERESIS_CM     5   // must reach STOP_CM + this before forward is allowed again
#define MAX_RANGE_CM    400   // HC-SR04 limit; "nothing in front" is reported as this
#define SLOW_MIN_SCALE  0.35f // speed factor right at the STOP edge of the slow zone
#define MIN_MOVE_PWM    110   // the slow zone never goes below this: at 94 the rover stood still, humming (floor, 27 Dec)

// ---------- Ultrasonic timing ----------
#define PING_INTERVAL_MS 60   // datasheet: >= 60 ms between pings (avoids old echoes)
#define ECHO_MAX_US   25000   // echo longer than this (~4.3 m) = nothing in range
#define MAX_MISSES        3   // this many pings with no echo at all -> SENSOR FAULT
#define FAR_JUMP_CM      15   // a sudden jump away bigger than this must be confirmed
#define FAR_JUMP_PINGS    8   // ... by this many pings in a row (about 0.5 s)

// ---------- Motor behaviour ----------
#define PWM_FREQ_HZ    1000   // works with slow (L298N) and fast (DRV8833) drivers; motors may hum
#define PWM_BITS          8   // duty 0-255
#define RAMP_STEP        15   // max PWM change per control tick (smooth start, protects battery)
#define KICK_PWM        200   // starting kick: a wheel at rest needs more push (front left starts late)
#define KICK_MIN_TARGET  60   // no kick for very slow commands
#define KICK_MS         200   // 0 = no kick
#define CONTROL_TICK_MS  20   // motor update rate = 50 Hz

// ---------- Sideways (crab) moves: the ultrasonic sensor only looks FORWARD ----------
#define CRAB_MAX_PWM    120     // sideways speed limit (blind direction) - human only, never autonomy

// ---------- Turn by X degrees (spin about the centre, arc, orbit) ----------
#define TURN_MIN_PWM    140     // slowest spin that still moves the rover. 29 Dec: at 120 it stood still at 52 of 90 deg
#define TURN_BOOST_PWM  200     // not turning although pushed: the power climbs step by step up to this
#define TURN_WAIT_MS    300     // no progress for this long = start climbing
#define TURN_MAX_PWM    160
#define TURN_KP         3.0f    // PWM per degree of remaining error
#define TURN_TOL_DEG    3.0f    // "close enough"
#define TURN_TIMEOUT_MS 9000    // give up (and report) if the turn takes longer
#define ARC_MAX_PWM     140     // fastest wheel during an arc / orbit move
#define ARC_TIMEOUT_MS 20000    // arcs and orbits travel further, so allow longer

// ---------- Stuck detection (only the wheel with the magnet) ----------
#define STALL_PWM        60     // only check when the motor is pushed at least this hard
#define STALL_TURNS       2.0f  // no pulse although the wheel should have turned this often = STUCK
#define STALL_TURNS_FIRST 3.0f  // same, until the real speed has been learnt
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
// Power saving: on the battery alone the ESP32 did not get going (27 Dec, 5 V supply suspected).
#define WIFI_TX_QUARTER_DBM 34  // Wi-Fi sending power in 0.25 dBm steps: 34 = 8.5 dBm (5 dBm tried 29 Dec: no gain seen) (full = 78). Less range, much smaller current peaks
#define CPU_MHZ            80   // 29 Dec, was 160: less current on the weak 5 V supply. 240 = full speed, 80 = slowest with Wi-Fi
#define WIFI_START_MS  12000   // longest time the low-voltage reset may stay off while Wi-Fi starts (motors stopped)
#define WIFI_AGAIN_MS   1000   // attempt refused by the hotspot = try again after this long
#define WIFI_RETRY_MS  15000   // not connected this long = start the Wi-Fi connection again
#define UDP_PORT        4210
#define CMD_TIMEOUT_MS   500  // drive command older than this -> motors stop (watchdog)
#define TELEMETRY_MS     100  // send status to laptop 10x per second

// ---------- Drive straight by distance ("D 30" = 30 cm, for stop-and-shoot mapping) ----------
#define DRIVE_PWM         150   // cruising speed for a measured move (one wheel starts late at 100)
#define DRIVE_MIN_PWM     110   // slowest speed near the end (must still move - TUNE on the floor)
#define HEADING_KP       4.0f   // steering PWM per degree off the starting heading (estimated heading)
#define DRIVE_TOL_M     0.02f   // stop within 2 cm of the target distance
#define DRIVE_TIMEOUT_MS 20000

// ---------- One LED for two jobs (not on the PCB: GPIO 23 -> 220 ohm -> LED + , LED - -> GND) ----------
// 1) Connection: steady ON = laptop connected, blinking = no message for LINK_TIMEOUT_MS.
// 2) Camera sync test ("L 5"): short flashes measure the time gap between the 2 phone cameras.
//    The LED must be visible to both cameras for that test.
#define PIN_LED            23
#define STATUS_BLINK_MS   300   // 300 ms on, 300 ms off while not connected
#define SYNC_ON_MS        100
#define SYNC_OFF_MS       400
#define SYNC_DARK_MS     4000   // LED stays dark this long after the last flash (the laptop is still recording)

// ---------- 16x2 text display (connector J3) ----------
#define PIN_LCD_RS         32
#define PIN_LCD_E          33
#define PIN_LCD_D4         25
#define PIN_LCD_D5         26
#define PIN_LCD_D6         27
#define PIN_LCD_D7         14
#define LCD_REFRESH_MS    300

// ---------- Wi-Fi signal ----------
#define WEAK_RSSI_DBM     -80   // weaker than this for 3 s while exploring -> return home (towards the router)
#define WEAK_RSSI_MS     3000

// ---------- Battery monitor (2S pack, 8.4 V full) - needs a divider, ask Member 2 ----------
#define BATTERY_ENABLED     0   // 1 once fitted: 20k from battery+ to pin, 10k from pin to GND
#define PIN_BATTERY        36   // "VP" pin, ADC1 (works while Wi-Fi is on) - kept free for this
#define BATT_DIVIDER     3.0f   // (20k + 10k) / 10k  -> 8.4 V shows as 2.8 V
#define BATT_CAL         1.00f  // fine-tune after comparing with a multimeter
#define BATT_LOW_V        6.8f  // warning
#define BATT_CRITICAL_V   6.4f  // for 5 s -> no new exploring, explorer goes home (protects the cells)
