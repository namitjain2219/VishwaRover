// ===== Wi-Fi link basics + "send one line to the laptop" (USB and Wi-Fi) =====
#pragma once
#include <WiFi.h>
#include <WiFiUdp.h>
#include <esp_wifi.h>
#include <soc/soc.h>
#include <soc/rtc_cntl_reg.h>

#if __has_include("secrets.h")
  #include "secrets.h"
  #define HAVE_WIFI 1
#else
  #define HAVE_WIFI 0
#endif

#if HAVE_WIFI
WiFiUDP udp;
IPAddress laptopIp; uint16_t laptopPort = 0;   // learnt from the packets the laptop sends
#endif

void sendLine(const char* msg) {
  Serial.println(msg);
#if HAVE_WIFI
  if (laptopPort != 0 && WiFi.status() == WL_CONNECTED) {
    udp.beginPacket(laptopIp, laptopPort);
    udp.print(msg);
    udp.endPacket();
  }
#endif
}
