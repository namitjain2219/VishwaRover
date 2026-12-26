// ===== HC-SR04 ultrasonic (interrupt based, so the main loop never waits) =====
#pragma once

volatile uint32_t echoRiseUs = 0, echoFallUs = 0;
volatile bool echoRose = false, echoFell = false;

void IRAM_ATTR onEchoChange() {
  if (digitalRead(PIN_US_ECHO)) { echoRiseUs = micros(); echoRose = true; }
  else                          { echoFallUs = micros(); echoFell = true; }
}

float lastRaw[3] = {MAX_RANGE_CM, MAX_RANGE_CM, MAX_RANGE_CM}; // last 3 readings
int   rawIndex = 0;
int   rawCount = 0;          // how many good readings we have (max 3)
int   missCount = 0;         // pings in a row with no echo at all
float distanceCm = -1;       // filtered distance (-1 = unknown)
uint32_t lastPingMs = 0;
bool  pingSent = false;

// Echoes can bounce twice and look too FAR for a moment (71 cm when really about 36, floor, 27 Dec).
// Nearer is believed at once; a sudden jump away only after FAR_JUMP_PINGS pings in a row say so.
int farPings = 0;
float trustNearFirst(float now, float next) {
  if (now >= 0 && next > now + FAR_JUMP_CM && ++farPings < FAR_JUMP_PINGS) return now;
  farPings = 0;
  return next;
}

float median3(float a, float b, float c) {
  if (a > b) { float t = a; a = b; b = t; }
  if (b > c) { float t = b; b = c; c = t; }
  if (a > b) { float t = a; a = b; b = t; }
  return b;
}

void ultrasonicSetup() {
  pinMode(PIN_US_TRIG, OUTPUT);
  digitalWrite(PIN_US_TRIG, LOW);
  pinMode(PIN_US_ECHO, INPUT);
  attachInterrupt(digitalPinToInterrupt(PIN_US_ECHO), onEchoChange, CHANGE);
}

void ultrasonicUpdate(uint32_t nowMs) {
  if (nowMs - lastPingMs < PING_INTERVAL_MS) return;
  lastPingMs = nowMs;

  // a) Look at the result of the PREVIOUS ping
  if (pingSent) {
    noInterrupts();
    bool rose = echoRose, fell = echoFell;
    uint32_t rise = echoRiseUs, fall = echoFallUs;
    interrupts();

    if (!rose || !fell) {
      missCount++;                              // sensor silent -> maybe unplugged
    } else {
      uint32_t width = fall - rise;             // echo pulse length in microseconds
      float cm = (width > ECHO_MAX_US) ? MAX_RANGE_CM : width / 58.0f;  // 58 us per cm (there and back)
      lastRaw[rawIndex] = cm;
      rawIndex = (rawIndex + 1) % 3;
      if (rawCount < 3) rawCount++;
      missCount = 0;
      distanceCm = trustNearFirst(distanceCm, (rawCount < 3) ? cm : median3(lastRaw[0], lastRaw[1], lastRaw[2]));
    }
  }

  // b) Fire a new ping
  noInterrupts(); echoRose = false; echoFell = false; interrupts();
  digitalWrite(PIN_US_TRIG, HIGH);
  delayMicroseconds(10);
  digitalWrite(PIN_US_TRIG, LOW);
  pingSent = true;
}
