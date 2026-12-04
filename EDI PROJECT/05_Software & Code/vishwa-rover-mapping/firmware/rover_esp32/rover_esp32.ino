// =====================================================================
//  Vishwa Rover - ESP32 firmware
//  Chassis: 4-wheel drive + 4-wheel steering (crab, spin about the centre, arcs, orbits).
//  Job: drive the motors + steering, ultrasonic + tilt safety stop, position tracking,
//       autonomy modes (explore / return home) and telemetry.
//  ALL heavy work (maps, depth) happens on the laptop, not here.
//
//  Safety rule: the stop decision is made HERE on the ESP32, every tick,
//  so the rover stops even if Wi-Fi or the laptop dies.
//
//  Files (all in this folder, read them in this order):
//    config.h      all pins + numbers to tune
//    ultrasonic.h  HC-SR04 distance
//    safety.h      CLEAR / SLOW / STOP / FAULT
//    wheels.h      where the 4 wheel modules are + what they are doing
//    odometry.h    4 encoders + steering + gyro -> position x, y, heading; tilt
//    motors.h      speed limit, safety, tilt, stuck check, steering, ramp, drivers
//    turn.h        turn by X degrees: spin, arc, orbit
//    straight.h    drive / crab exactly X cm (stop-and-shoot mapping)
//    net.h         Wi-Fi basics + send a line to the laptop
//    extras.h      camera sync LED, Wi-Fi signal, battery voltage
//    autonomy.h    MANUAL / EXPLORE / RETURN_HOME / PARKED + 15 s rule
//    comms.h       commands in, telemetry out, time sync
//
//  Board: "ESP32 Dev Module" (tested to compile on ESP32 Arduino core 4.0.0).
// =====================================================================
#include "config.h"
#include "wheels.h"
#include "ultrasonic.h"
#include "safety.h"
#include "odometry.h"
#include "motors.h"
#include "turn.h"
#include "straight.h"
#include "net.h"
#include "extras.h"
#include "autonomy.h"
#include "comms.h"

void setup() {
  Serial.begin(SERIAL_BAUD);
  motorsSetup();             // motors braked + wheels straight first, before anything else
  extrasSetup();
  ultrasonicSetup();
  odometrySetup();           // keep the rover STILL here (~1 s gyro calibration)
#if HAVE_WIFI
  wifiSetup();
#endif
  Serial.println("# Vishwa Rover ESP32 ready");
  Serial.print("# gyro: ");     Serial.println(gyroOk ? "OK" : "NOT FOUND (heading from encoders only)");
  Serial.print("# encoders: "); Serial.println(ENCODERS_ENABLED ? "ON" : "OFF (no position / return home)");
}

uint32_t lastControlMs = 0;
void loop() {
  uint32_t now = millis();

  readSerial(now);
#if HAVE_WIFI
  readUdp(now);
#endif

  ultrasonicUpdate(now);
  extrasUpdate(now);                         // sync LED, Wi-Fi signal, battery

  if (now - lastControlMs >= CONTROL_TICK_MS) {
    lastControlMs = now;
    updateSafety();                          // 1. what does the sensor say?
    odometryUpdate(now);                     // 2. where am I? (+ tilt)
    if (mode != RETURN_HOME) recordCrumb();  // 3. drop breadcrumbs (not while going back)
    int L, R, side; bool autoLimit;
    autonomyStep(now, L, R, side, autoLimit);  // 4. who is in control, what do they want?
    driveMotors(L, R, side, autoLimit, now);   // 5. safety + tilt + stuck + steering + ramp -> motors
  }

  sendTelemetry(now);
}
