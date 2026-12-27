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
//    bootlog.h     start-up diary (why did it start, how far did it get)
//    ultrasonic.h  HC-SR04 distance
//    safety.h      CLEAR / SLOW / STOP / FAULT
//    wheels.h      where the 4 wheel modules are + what they are doing
//    soft_i2c.h    talks to the motion sensor without ever freezing
//    wheel_sensor.h  distance from 1 Hall sensor + 1 magnet
//    odometry.h    wheel sensor + steering -> estimated x, y, heading; motion sensor -> heading, tilt
//    motors.h      speed limit, safety, tilt, stuck check, steering, ramp, drivers
//    turn.h        turn by X degrees: spin, arc, orbit
//    straight.h    drive / crab exactly X cm (stop-and-shoot mapping)
//    net.h         Wi-Fi basics + send a line to the laptop
//    extras.h      status + camera sync LED, Wi-Fi signal, battery voltage
//    autonomy.h    MANUAL / EXPLORE / RETURN_HOME / PARKED + 15 s rule
//    lcd.h         16x2 text display
//    comms.h       commands in, telemetry out, time sync
//
//  Board: "ESP32 Dev Module" (compiled with ESP32 Arduino core 2.0.17).
// =====================================================================
#include "config.h"
#include "bootlog.h"
#include "wheels.h"
#include "ultrasonic.h"
#include "safety.h"
#include "wheel_sensor.h"
#include "odometry.h"
#include "motors.h"
#include "turn.h"
#include "straight.h"
#include "net.h"
#include "extras.h"
#include "autonomy.h"
#include "lcd.h"
#include "comms.h"

void setup() {
  setCpuFrequencyMhz(CPU_MHZ);
  Serial.setTxBufferSize(2048);  // messages wait here instead of holding up the loop
  Serial.begin(SERIAL_BAUD);
  motorsSetup();             // motors braked + wheels straight first, before anything else
  bootLogStart();
  extrasSetup();
  ultrasonicSetup();
  odometrySetup();
  lcdSetup();
  bootMark(2);
#if HAVE_WIFI
  wifiSetup();
#endif
  Serial.println("# Vishwa Rover ESP32 ready");
  Serial.printf("# start reason: %d (1 = power on / EN button, 9 = voltage dropped too low)\n", (int)esp_reset_reason());
  Serial.print("# tilt sensor: ");  Serial.println(!accelOk ? "NOT FOUND (no tilt safety)" : isMpu ? "MPU60xx/65xx OK" : "ADXL345 OK");
  Serial.print("# gyro: ");         Serial.println(gyroOk ? "OK" : "NONE (heading estimated from the wheels)");
  Serial.print("# wheel sensor: "); Serial.println(ENCODERS_ENABLED ? "ON (1 magnet)" : "OFF (no position / return home)");
}

uint32_t lastControlMs = 0;
uint32_t lastLoopMs = 0;
void loop() {
  uint32_t now = millis();
  if (lastLoopMs) loopMaxMs = max(loopMaxMs, now - lastLoopMs);
  lastLoopMs = now;

  readSerial(now);
#if HAVE_WIFI
  readUdp(now);
#endif

  ultrasonicUpdate(now);
#if ENCODERS_ENABLED
  hallUpdate(now);
#endif
  extrasUpdate(now);                         // sync LED, Wi-Fi signal, battery
  statusLedUpdate(now, linkAlive(now));      // steady = laptop connected, blinking = not
  lcdUpdate(now, linkAlive(now));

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
