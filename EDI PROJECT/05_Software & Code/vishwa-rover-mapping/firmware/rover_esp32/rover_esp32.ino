// =====================================================================
//  Vishwa Rover - ESP32 firmware
//  Job: drive the motors, ultrasonic safety stop, position tracking,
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
//    odometry.h    encoders + gyro -> position x, y, heading
//    motors.h      speed limit, safety, stuck check, ramp, driver
//    turn.h        turn by X degrees
//    autonomy.h    MANUAL / EXPLORE / RETURN_HOME / PARKED + 15 s rule
//    comms.h       commands in, telemetry out
//
//  Board: "ESP32 Dev Module" in Arduino IDE (ESP32 core 2.x or 3.x).
// =====================================================================
#include "config.h"
#include "ultrasonic.h"
#include "safety.h"
#include "odometry.h"
#include "motors.h"
#include "turn.h"
#include "autonomy.h"
#include "comms.h"

void setup() {
  Serial.begin(SERIAL_BAUD);
  motorsSetup();             // motors braked first, before anything else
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

  if (now - lastControlMs >= CONTROL_TICK_MS) {
    lastControlMs = now;
    updateSafety();                          // 1. what does the sensor say?
    odometryUpdate(now, outLeft, outRight);  // 2. where am I?
    if (mode != RETURN_HOME) recordCrumb();  // 3. drop breadcrumbs (not while going back)
    int L, R; bool autoLimit;
    autonomyStep(now, L, R, autoLimit);      // 4. who is in control, what do they want?
    driveMotors(L, R, autoLimit, now);       // 5. safety + stuck + ramp -> motors
  }

  sendTelemetry(now);
}
