// ===== 16x2 text display (HD44780 type, 4-bit wiring, RW tied to GND) =====
// Line 1: safety state + distance.   Line 2: a warning, or mode + laptop link.
// Sends one character per loop() (~0.1 ms), so the display never delays the safety stop.
#pragma once

const int LCD_DATA[4] = {PIN_LCD_D4, PIN_LCD_D5, PIN_LCD_D6, PIN_LCD_D7};
char lcdText[2][17] = {"Vishwa Rover    ", "starting...     "};
int lcdPos = 0;                              // 0-33: per line 1 cursor move + 16 characters
uint32_t lcdNextMs = 0;

void lcdNibble(uint8_t v) {
  for (int i = 0; i < 4; i++) digitalWrite(LCD_DATA[i], (v >> i) & 1);
  delayMicroseconds(1);
  digitalWrite(PIN_LCD_E, HIGH);
  delayMicroseconds(1);
  digitalWrite(PIN_LCD_E, LOW);
  delayMicroseconds(1);
}

void lcdSend(uint8_t v, bool isText) {
  digitalWrite(PIN_LCD_RS, isText ? HIGH : LOW);
  lcdNibble(v >> 4);
  lcdNibble(v & 0x0F);
  delayMicroseconds(50);
}

// Send the next piece of the text
void lcdTick() {
  int row = lcdPos / 17, col = lcdPos % 17;
  if (col == 0) lcdSend(row ? 0xC0 : 0x80, false);
  else          lcdSend(lcdText[row][col - 1], true);
  lcdPos++;
}

void lcdSetup() {
  for (int i = 0; i < 4; i++) pinMode(LCD_DATA[i], OUTPUT);
  pinMode(PIN_LCD_RS, OUTPUT);
  pinMode(PIN_LCD_E, OUTPUT);
  digitalWrite(PIN_LCD_RS, LOW);
  digitalWrite(PIN_LCD_E, LOW);
  delay(50);                                 // display needs time after power-on
  for (int i = 0; i < 3; i++) { lcdNibble(0x3); delay(5); }
  lcdNibble(0x2); delay(1);                  // 4-bit mode
  lcdSend(0x28, false);                      // 2 lines
  lcdSend(0x0C, false);                      // on, no cursor
  lcdSend(0x06, false);                      // write left to right
  lcdSend(0x01, false); delay(2);            // clear
  while (lcdPos < 34) lcdTick();
}

void lcdUpdate(uint32_t nowMs, bool connected) {
  if (lcdPos < 34) { lcdTick(); return; }
  if ((int32_t)(nowMs - lcdNextMs) < 0) return;
  lcdNextMs = nowMs + LCD_REFRESH_MS;

  char a[24], b[24];
  if (safety == FAULT) snprintf(a, sizeof(a), "NO ULTRASONIC");
  else                 snprintf(a, sizeof(a), "%s %d cm", safetyName[safety], (int)distanceCm);
  if (estop)                 snprintf(b, sizeof(b), "EMERGENCY STOP");
  else if (tiltAlarm)        snprintf(b, sizeof(b), "TOO STEEP");
  else if (isStalled(nowMs)) snprintf(b, sizeof(b), "WHEEL STUCK");
  else if (needHelp)         snprintf(b, sizeof(b), "NEEDS HELP");
  else if (!accelOk)         snprintf(b, sizeof(b), "NO TILT SENSOR");
  else                       snprintf(b, sizeof(b), "%s %s", modeName[mode], connected ? "LINK OK" : "NO LINK");
  snprintf(lcdText[0], 17, "%-16.16s", a);
  snprintf(lcdText[1], 17, "%-16.16s", b);
  lcdPos = 0;
}
