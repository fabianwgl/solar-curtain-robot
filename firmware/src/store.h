// Settings (flash) and the state that only has to survive deep sleep (RTC memory).
#pragma once
#include <Arduino.h>

#include "core.h"

namespace store {

struct Settings {
  String ssid, pass;
  String host, device;     // hub address and this robot's id ("curtain-...")
  uint16_t port = 80;
  uint8_t key[32] = {};
  bool paired = false;     // host, device and key are all there
  String tz = "UTC0";      // POSIX time zone, for the schedule
  int32_t travel = 0;      // encoder counts from the open end to the closed end; 0 = not calibrated
  bool invert = false;     // robot mounted the other way round: swaps open and close
  bool encFlip = false;    // encoder counts backwards relative to the motor
  uint16_t pollS = 300;    // seconds between hub contacts
  core::Entry sched[core::MAX_ENTRIES] = {};
  uint8_t schedCount = 0, schedVersion = 0;
  int8_t dawnPercent = -1, duskPercent = -1;  // position to take at dawn / dusk; -1 = off
  uint16_t vbatCal = 1000;                    // per mille correction of the supply and cell reading
};

struct Rtc {
  uint32_t magic;
  int32_t counts;              // position (0 = open end)
  uint32_t lastScheduleCheck;  // unix time
  uint32_t nextHubAt;
  uint32_t lastCommandId;
  uint32_t lastMoveAt;
  uint32_t buttonEvents;       // counts button actions, so the hub can pass each one to the other robot once
  uint32_t lastButtonAt;
  uint8_t lastButtonPercent;
  uint8_t battery;             // core::Battery
  uint16_t cellMv;             // last reading of the cell
  uint32_t cellAt;             // when that was
  core::Light light;
  uint8_t lastResult;          // motor::Result of the last move
  uint8_t lastSource;
  int8_t lastDirection;        // +1 = last move was towards open, -1 = towards closed, 0 = none yet
  uint32_t boot;               // nonce part: goes up at every cold start
  uint64_t seq;                // nonce part: goes up with every message
  uint8_t bssid[6];
  uint8_t channel;             // 0 = not known: scan
  uint16_t hubFails;
  bool buttonStuck;            // it was still down after 6 s: ignored until it has been up
  core::Ghosts ghosts;
  uint32_t buttonMuteUntil;    // the button does not wake the chip before this
  uint16_t brownouts;          // restarts because the supply dipped (kept in flash)
};

extern Settings cfg;
extern Rtc& rtc;

bool begin();  // true on a cold start (the sleep memory was empty)
void saveWifi(const String& ssid, const String& pass);
bool saveHub(const String& host, uint16_t port, const String& device, const String& hexKey);
void saveMotion();    // travel, invert, encFlip
void savePosition();  // rtc.counts
void saveCommandId(); // rtc.lastCommandId: a restart must not run the same hub command again
void countBrownout();
void saveButtonEvents();  // the hub compares this number: it must survive a battery swap
void saveSchedule();
void saveGeneral();   // pollS, tz, dawn/dusk, vbatCal
void bumpBoot(uint32_t by);
void factoryReset();

}  // namespace store
