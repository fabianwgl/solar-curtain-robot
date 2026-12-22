#include "store.h"

#include <Preferences.h>

namespace store {
namespace {

constexpr uint32_t MAGIC = 0xC0A7A102;
constexpr char NS[] = "curtain";
RTC_DATA_ATTR Rtc g_rtc;
Preferences g_prefs;

int hexValue(char c) {
  if (c >= '0' && c <= '9') return c - '0';
  if (c >= 'a' && c <= 'f') return c - 'a' + 10;
  if (c >= 'A' && c <= 'F') return c - 'A' + 10;
  return -1;
}

}  // namespace

Settings cfg;
Rtc& rtc = g_rtc;

bool begin() {
  g_prefs.begin(NS, false);
  cfg.ssid = g_prefs.getString("ssid", "");
  cfg.pass = g_prefs.getString("pass", "");
  cfg.host = g_prefs.getString("host", "");
  cfg.device = g_prefs.getString("dev", "");
  cfg.port = g_prefs.getUShort("port", 80);
  size_t keyLen = g_prefs.getBytes("key", cfg.key, sizeof cfg.key);
  cfg.paired = keyLen == sizeof cfg.key && cfg.host.length() && cfg.device.length();
  cfg.tz = g_prefs.getString("tz", "UTC0");
  cfg.travel = g_prefs.getInt("travel", 0);
  cfg.invert = g_prefs.getBool("invert", false);
  cfg.encFlip = g_prefs.getBool("encflip", false);
  cfg.pollS = g_prefs.getUShort("poll", 300);
  if (cfg.pollS < 30) cfg.pollS = 30;
  cfg.dawnPercent = g_prefs.getChar("dawn", -1);
  cfg.duskPercent = g_prefs.getChar("dusk", -1);
  cfg.vbatCal = g_prefs.getUShort("vbatcal", 1000);
  cfg.schedVersion = g_prefs.getUChar("schedv", 0);
  uint8_t raw[4 * core::MAX_ENTRIES];
  size_t got = g_prefs.getBytes("sched", raw, sizeof raw);
  cfg.schedCount = 0;
  for (size_t i = 0; i + 4 <= got && cfg.schedCount < core::MAX_ENTRIES; i += 4) {
    core::Entry e{raw[i], (uint16_t)(raw[i + 1] << 8 | raw[i + 2]), raw[i + 3]};
    if (core::validEntry(e)) cfg.sched[cfg.schedCount++] = e;
  }

  bool cold = g_rtc.magic != MAGIC;
  if (cold) {
    g_rtc = Rtc{};
    g_rtc.magic = MAGIC;
    g_rtc.counts = g_prefs.getInt("pos", 0);  // where the last move ended, assuming nobody moved the curtain since
    g_rtc.lastCommandId = g_prefs.getUInt("cmd", 0);
    g_rtc.brownouts = g_prefs.getUShort("brown", 0);
    g_rtc.buttonEvents = g_prefs.getUInt("btn", 0);
    g_rtc.boot = g_prefs.getUInt("boot", 0) + 1;  // saved before first use, so a restart never repeats a nonce
    g_prefs.putUInt("boot", g_rtc.boot);
  }
  g_prefs.end();
  return cold;
}

void saveWifi(const String& ssid, const String& pass) {
  cfg.ssid = ssid;
  cfg.pass = pass;
  g_prefs.begin(NS, false);
  g_prefs.putString("ssid", ssid);
  g_prefs.putString("pass", pass);
  g_prefs.end();
  rtc.channel = 0;
}

bool saveHub(const String& host, uint16_t port, const String& device, const String& hexKey) {
  if (!host.length() || host.length() > 63 || !port || !device.startsWith("curtain-") || device.length() > 31 ||
      hexKey.length() != 64) {
    return false;
  }
  uint8_t key[32];
  for (int i = 0; i < 32; i++) {
    int hi = hexValue(hexKey[2 * i]), lo = hexValue(hexKey[2 * i + 1]);
    if (hi < 0 || lo < 0) return false;
    key[i] = (uint8_t)(hi << 4 | lo);
  }
  cfg.host = host;
  cfg.port = port;
  cfg.device = device;
  memcpy(cfg.key, key, sizeof key);
  cfg.paired = true;
  g_prefs.begin(NS, false);
  g_prefs.putString("host", host);
  g_prefs.putUShort("port", port);
  g_prefs.putString("dev", device);
  g_prefs.putBytes("key", key, sizeof key);
  g_prefs.end();
  return true;
}

void saveMotion() {
  g_prefs.begin(NS, false);
  g_prefs.putInt("travel", cfg.travel);
  g_prefs.putBool("invert", cfg.invert);
  g_prefs.putBool("encflip", cfg.encFlip);
  g_prefs.end();
}

void savePosition() {
  g_prefs.begin(NS, false);
  if (g_prefs.getInt("pos", INT32_MIN) != rtc.counts) g_prefs.putInt("pos", rtc.counts);
  g_prefs.end();
}

void saveCommandId() {
  g_prefs.begin(NS, false);
  g_prefs.putUInt("cmd", rtc.lastCommandId);
  g_prefs.end();
}

void saveButtonEvents() {
  g_prefs.begin(NS, false);
  g_prefs.putUInt("btn", rtc.buttonEvents);
  g_prefs.end();
}

void countBrownout() {
  rtc.brownouts++;
  g_prefs.begin(NS, false);
  g_prefs.putUShort("brown", rtc.brownouts);
  g_prefs.end();
}

void saveSchedule() {
  uint8_t raw[4 * core::MAX_ENTRIES];
  for (size_t i = 0; i < cfg.schedCount; i++) {
    raw[4 * i] = cfg.sched[i].days;
    raw[4 * i + 1] = (uint8_t)(cfg.sched[i].minute >> 8);
    raw[4 * i + 2] = (uint8_t)cfg.sched[i].minute;
    raw[4 * i + 3] = cfg.sched[i].percent;
  }
  g_prefs.begin(NS, false);
  if (cfg.schedCount) {
    g_prefs.putBytes("sched", raw, 4 * cfg.schedCount);
  } else {
    g_prefs.remove("sched");
  }
  g_prefs.putUChar("schedv", cfg.schedVersion);
  g_prefs.end();
}

void saveGeneral() {
  g_prefs.begin(NS, false);
  g_prefs.putUShort("poll", cfg.pollS);
  g_prefs.putString("tz", cfg.tz);
  g_prefs.putChar("dawn", cfg.dawnPercent);
  g_prefs.putChar("dusk", cfg.duskPercent);
  g_prefs.putUShort("vbatcal", cfg.vbatCal);
  g_prefs.end();
}

void bumpBoot(uint32_t by) {
  rtc.boot += by;
  rtc.seq = 0;
  g_prefs.begin(NS, false);
  g_prefs.putUInt("boot", rtc.boot);
  g_prefs.end();
}

void factoryReset() {
  uint32_t boot = rtc.boot;
  g_prefs.begin(NS, false);
  g_prefs.clear();
  g_prefs.putUInt("boot", boot);  // the nonce counter must never go back
  g_prefs.end();
  g_rtc.magic = 0;
}

}  // namespace store
