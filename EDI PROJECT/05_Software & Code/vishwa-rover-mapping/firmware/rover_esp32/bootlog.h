// ===== Start-up diary: kept in flash, survives power loss =====
// Answers "what happened while no cable was plugged in?" without a multimeter.
// Each earlier start is written as reason/stage, newest last, e.g. "1/4 9/3 9/3":
//   reason  1 = power on or EN button, 9 = voltage dropped too low (brown-out), others: esp_reset_reason()
//   stage   how far it got: 1 = code started, 2 = sensors done, 3 = Wi-Fi started, 4 = Wi-Fi connected (3 and 4 only once the low-voltage reset is on again)
#pragma once
#include <Preferences.h>

Preferences diary;
uint8_t bootStage = 0;

void bootMark(uint8_t stage) {
  if (stage <= bootStage) return;
  bootStage = stage;
  diary.putUChar("stage", stage);
}

void bootLogStart() {
  diary.begin("starts", false);
  String past = diary.getString("past", "");
  uint8_t oldReason = diary.getUChar("reason", 0);
  if (oldReason) past += String(past.length() ? " " : "") + oldReason + "/" + diary.getUChar("stage", 0);
  while (past.length() > 60) past = past.substring(past.indexOf(' ') + 1);   // keep the last ~15
  diary.putString("past", past);
  diary.putUChar("reason", (uint8_t)esp_reset_reason());
  Serial.printf("# earlier starts (reason/stage): %s\n", past.c_str());
  bootMark(1);
}
