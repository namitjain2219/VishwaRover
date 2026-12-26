// ===== Small I2C driver that can never freeze the rover =====
// The ESP32's own I2C driver (Wire, core 2.0.17) stops the whole program for 1 second when motor
// noise upsets the wires (measured on the rover, 27 Dec 2026). During that second the obstacle stop
// would not work. This one switches the two pins by hand: a disturbed read just fails, at once,
// and the next tick tries again. One full sensor read takes about 1 ms.
#pragma once

int i2cSda = -1, i2cScl = -1;

inline void sdaSet(bool high) { digitalWrite(i2cSda, high); delayMicroseconds(1); }   // open drain: "high" = let go
inline void sclSet(bool high) { digitalWrite(i2cScl, high); delayMicroseconds(1); }

void i2cBegin(int sda, int scl) {
  i2cSda = sda; i2cScl = scl;
  digitalWrite(sda, HIGH); digitalWrite(scl, HIGH);
  pinMode(sda, INPUT_PULLUP | OUTPUT_OPEN_DRAIN);
  pinMode(scl, INPUT_PULLUP | OUTPUT_OPEN_DRAIN);
  digitalWrite(sda, HIGH); digitalWrite(scl, HIGH);
  delayMicroseconds(10);
}

void i2cStop() { sdaSet(0); sclSet(1); sdaSet(1); }

bool i2cStart() {
  sdaSet(1); sclSet(1);
  if (!digitalRead(i2cSda)) {                    // sensor stuck in the middle of a byte: clock it free
    for (int i = 0; i < 9 && !digitalRead(i2cSda); i++) { sclSet(0); sclSet(1); }
    i2cStop();
  }
  if (!digitalRead(i2cSda) || !digitalRead(i2cScl)) return false;
  sdaSet(0); sclSet(0);
  return true;
}

bool i2cWriteByte(uint8_t b) {                   // true = the sensor answered
  for (int i = 7; i >= 0; i--) { sdaSet((b >> i) & 1); sclSet(1); sclSet(0); }
  sdaSet(1); sclSet(1);
  bool ok = !digitalRead(i2cSda);
  sclSet(0);
  return ok;
}

uint8_t i2cReadByte(bool more) {
  uint8_t b = 0;
  sdaSet(1);
  for (int i = 0; i < 8; i++) { sclSet(1); b = (b << 1) | digitalRead(i2cSda); sclSet(0); }
  sdaSet(!more); sclSet(1); sclSet(0); sdaSet(1);
  return b;
}

bool i2cPresent(uint8_t addr) {
  bool ok = i2cStart() && i2cWriteByte(addr << 1);
  i2cStop();
  return ok;
}

bool i2cWriteReg(uint8_t addr, uint8_t reg, uint8_t val) {
  bool ok = i2cStart() && i2cWriteByte(addr << 1) && i2cWriteByte(reg) && i2cWriteByte(val);
  i2cStop();
  return ok;
}

bool i2cReadRegs(uint8_t addr, uint8_t reg, uint8_t *buf, int n) {
  bool ok = i2cStart() && i2cWriteByte(addr << 1) && i2cWriteByte(reg)
         && i2cStart() && i2cWriteByte((addr << 1) | 1);
  if (ok) for (int i = 0; i < n; i++) buf[i] = i2cReadByte(i < n - 1);
  i2cStop();
  return ok;
}
