// Solar curtain robot. The chip sleeps almost all the time; one wake-up does:
//   measure battery / panel / temperature -> button -> daylight and schedule -> hub (when due) -> sleep again.
#include <Arduino.h>

#include "config.h"
#include "console.h"
#include "core.h"
#include "driver/rtc_io.h"
#include "esp_sleep.h"
#include "hub.h"
#include "motor.h"
#include "pins.h"
#include "power.h"
#include "store.h"

using store::cfg;
using store::rtc;
using R = motor::Result;

namespace {

enum class Source : uint8_t { None, Button, Schedule, Light, Hub, Console };

const char* sourceName(uint8_t s) {
  static const char* const names[] = {"none", "button", "schedule", "light", "hub", "console"};
  return s < 6 ? names[s] : "?";
}

const char* batteryName(core::Battery b) {
  return b == core::Battery::Normal ? "ok" : b == core::Battery::Low ? "low" : "critical";
}

uint32_t g_awakeUntil = 0, g_lastCycle = 0, g_reportAt = 0;
bool g_cycled = false, g_forceSleep = false;
bool g_hubLive = false;  // the hub answered in this wake-up: a running move asks it for "stop"
uint16_t g_vbat = 0, g_panel = 0;
float g_temp = 0, g_cell = NAN;  // chip; cell (NAN = not measurable now)
bool g_buttonArmed = true;       // false from a press until the button has been up again
bool g_charging = false;
const char* g_wake = "power-on";

core::Battery battery() { return (core::Battery)rtc.battery; }
uint32_t now() { return (uint32_t)time(nullptr); }
void led(bool on) { digitalWrite(pin::LED, on ? LOW : HIGH); }

void blink(int times, int ms) {
  for (int i = 0; i < times; i++) {
    led(true);
    delay(ms);
    led(false);
    delay(ms);
  }
}

void stayAwake(uint32_t ms) {
  uint32_t until = millis() + ms;
  if ((int32_t)(until - g_awakeUntil) > 0 || (int32_t)(g_awakeUntil - millis()) <= 0) g_awakeUntil = until;
}

int percentNow() { return cfg.travel > 0 ? core::percentForCounts(motor::counts(), cfg.travel) : -1; }

// ---------------------------------------------------------------- hub
int statusJson(char* out, size_t max, const char* state) {
  char cell[12] = "null";
  if (!isnan(g_cell)) snprintf(cell, sizeof cell, "%.1f", g_cell);
  return snprintf(out, max,
                  "{\"fw\":\"%s\",\"state\":\"%s\",\"pos\":%d,\"cal\":%d,\"travel_mm\":%d,\"mv\":%u,\"panel_mv\":%u,"
                  "\"temp_c\":%.1f,\"cell_c\":%s,\"charging\":%d,\"charge_blocked\":%d,\"battery\":\"%s\","
                  "\"last\":{\"by\":\"%s\",\"result\":\"%s\",\"at\":%lu},\"cmd\":%lu,"
                  "\"button\":{\"n\":%lu,\"pos\":%u,\"at\":%lu},\"poll_s\":%u,\"sched_v\":%u,\"rssi\":%d,"
                  "\"wake\":\"%s\",\"fails\":%u,\"brownouts\":%u}",
                  FW_VERSION, state, percentNow(), cfg.travel > 0 ? 1 : 0, (int)lroundf(core::countsToMm(cfg.travel)),
                  (unsigned)g_vbat, (unsigned)g_panel, g_temp, cell, g_charging ? 1 : 0, rtc.chargeBlocked ? 1 : 0,
                  batteryName(battery()), sourceName(rtc.lastSource), motor::name((R)rtc.lastResult),
                  (unsigned long)rtc.lastMoveAt, (unsigned long)rtc.lastCommandId, (unsigned long)rtc.buttonEvents,
                  (unsigned)rtc.lastButtonPercent, (unsigned long)rtc.lastButtonAt, (unsigned)cfg.pollS,
                  (unsigned)cfg.schedVersion, hub::rssi(), g_wake, (unsigned)rtc.hubFails, (unsigned)rtc.brownouts);
}

// One status report. The reply sets the clock; the rest of it is for the caller.
bool talk(const char* state, core::Reply* rep) {
  char json[640];
  int n = statusJson(json, sizeof json, state);
  if (n <= 0 || n >= (int)sizeof json) return false;
  uint8_t raw[core::REPLY_MAX];
  int r = hub::exchange("curtain", (const uint8_t*)json, n, raw, sizeof raw);
  if (r < 0 || !core::parseReply(raw, r, rep)) {
    LOG("HUB error %d\n", r);
    return false;
  }
  if (rep->clockMs) hub::setClock(rep->clockMs);
  return true;
}

void applySettings(const core::Reply& rep) {
  if (rep.pollS >= 30 && rep.pollS != cfg.pollS) {
    cfg.pollS = rep.pollS;
    store::saveGeneral();
  }
  if (rep.schedVersion && rep.schedVersion != cfg.schedVersion) {
    cfg.schedVersion = rep.schedVersion;
    cfg.schedCount = rep.schedCount;
    for (size_t i = 0; i < rep.schedCount; i++) cfg.sched[i] = rep.sched[i];
    store::saveSchedule();
    LOG("HUB schedule v%u: %u entries\n", (unsigned)cfg.schedVersion, (unsigned)cfg.schedCount);
  }
}

// ---------------------------------------------------------------- moves
// Runs one piece of a move and waits for it. Stall, obstacle, time limit, low voltage and the button are
// watched by the motor task itself; this loop only adds "stop" from the console and from the hub.
R runSegment(int32_t target, uint16_t motorMv, uint32_t timeoutMs) {
  if (motor::stopRequested()) return R::Stopped;  // asked for between two pieces of the same job
  if (!motor::start(motor::Move{target, motorMv, timeoutMs})) return R::None;
  uint32_t lastHub = millis(), n = 0;
  int missed = 0;
  while (motor::busy()) {
    delay(20);
    led((++n / 8) & 1);
    if (console::stopTyped()) motor::stop();
    if (g_hubLive && millis() - lastHub > 1500) {
      core::Reply rep;
      if (!talk("moving", &rep)) {
        if (++missed >= 2) g_hubLive = false;
      } else if (rep.command == core::Command::Stop && rep.commandId != rtc.lastCommandId) {
        motor::stop();  // first: the flash write below holds everything else up for a moment
        rtc.lastCommandId = rep.commandId;
        store::saveCommandId();
      }
      lastHub = millis();
    }
  }
  led(false);
  return motor::result();
}

uint32_t timeLimit(int32_t distanceCounts) {
  float mm = fabsf(core::countsToMm(distanceCounts));
  uint32_t ms = 5000 + (uint32_t)(mm / tune::MIN_SPEED_MM_S * 1000.0f);
  return ms > tune::MAX_MOVE_MS ? tune::MAX_MOVE_MS : ms;
}

bool endFelt(R r) { return r == R::Blocked || r == R::Stalled; }

// A small step away from an end, so the roller does not stay pressed against it. direction: +1 = towards closed.
void backOff(int direction) {
  runSegment(motor::counts() + direction * core::mmToCounts(tune::BACK_OFF_MM), tune::CRUISE_MV, 3000);
}

void finishMove(R r, Source by, int towardsOpen) {
  rtc.counts = motor::counts();
  rtc.lastResult = (uint8_t)r;
  rtc.lastSource = (uint8_t)by;
  rtc.lastDirection = (int8_t)towardsOpen;
  rtc.lastMoveAt = now();
  store::savePosition();
  LOG("MOVE %s (by %s): now %d %% open, %ld counts\n", motor::name(r), sourceName((uint8_t)by), percentNow(),
      (long)rtc.counts);
  if (r == R::WrongWay) LOG("the encoder counts backwards: type 'encflip'\n");
  // the press that stopped a move must end here, or it would start the next one
  uint32_t t0 = millis();
  while (digitalRead(pin::BUTTON) == LOW && millis() - t0 < 5000) delay(10);
}

R refuseLowBattery(Source by) {
  LOG("battery critical (%u mV): no move\n", (unsigned)g_vbat);
  rtc.lastResult = (uint8_t)R::LowVoltage;
  rtc.lastSource = (uint8_t)by;
  rtc.lastMoveAt = now();
  blink(5, 60);
  return R::LowVoltage;
}

// A short run away from the end before feeling for it: the run back then starts at normal speed, and "much slower" shows.
void backUp(int direction) {
  runSegment(motor::counts() + direction * core::mmToCounts(tune::RUN_UP_MM), tune::CRUISE_MV, 6000);
}

// Goes to `percent` open (100 = open, 0 = closed).
R moveTo(int percent, Source by) {
  motor::clearStop();
  if (battery() == core::Battery::Critical) return refuseLowBattery(by);
  int32_t from = motor::counts();
  R r;
  if (cfg.travel <= 0) {
    // Not calibrated: only "all the way", until the motor feels the end.
    if (percent != 0 && percent != 100) {
      LOG("not calibrated: only open and close work\n");
      return R::None;
    }
    int direction = percent == 100 ? -1 : 1;
    backUp(-direction);
    r = runSegment(from + direction * core::mmToCounts(tune::MAX_TRAVEL_MM), tune::CRUISE_MV, tune::MAX_MOVE_MS);
    if (endFelt(r)) {
      backOff(-direction);
      r = motor::stopRequested() ? R::Stopped : R::Reached;
      if (percent == 100) motor::setCounts(0);
    }
    finishMove(r, by, -direction);
    return r;
  }
  int32_t target = core::countsForPercent(percent, cfg.travel);
  int towardsOpen = target < from ? 1 : -1;
  if (percent == 100) {
    int32_t zone = core::mmToCounts(tune::HOME_ZONE_MM);
    r = from > zone ? runSegment(zone, tune::CRUISE_MV, timeLimit(from - zone)) : R::Reached;
    if (endFelt(r)) {
      // The end came before it was expected: the curtain was moved by hand, or something is in the way. Take it as the
      // open end, or every later move would be off by the same amount. If it was an obstacle, the next runs put it right.
      bool far = motor::counts() > zone + core::mmToCounts(tune::FAR_OFF_MM);
      backOff(+1);
      motor::setCounts(0);
      if (!far) r = R::Reached;
    } else if (r == R::Reached) {
      // Creep the rest and press lightly against the open end: this takes out the slip that has added up.
      r = runSegment(motor::counts() - 2 * zone - cfg.travel / 10, tune::CREEP_MV, 20000);
      if (endFelt(r)) {
        backOff(+1);
        r = R::Reached;
      }
      if (r == R::Reached) motor::setCounts(0);
    }
    towardsOpen = 1;
  } else if (abs(target - from) < core::mmToCounts(1.0f)) {
    r = R::Reached;  // already there
  } else {
    r = runSegment(target, tune::CRUISE_MV, timeLimit(target - from));
  }
  finishMove(r, by, towardsOpen);
  return r;
}

// Finds both ends: first the open end, then the closed end. Where the curtain should stop short of the rod's end
// (two curtains meeting in the middle), press the button at that point during the second run.
bool calibrate(Source by) {
  if (battery() == core::Battery::Critical) {
    refuseLowBattery(by);
    return false;
  }
  motor::clearStop();
  int32_t far = core::mmToCounts(tune::MAX_TRAVEL_MM);
  LOG("CAL 1/2: to the open end\n");
  backUp(+1);
  R r = runSegment(motor::counts() - far, tune::CRUISE_MV, tune::MAX_MOVE_MS);
  if (!endFelt(r)) {
    finishMove(r, by, 1);
    LOG("CAL failed at the open end: %s\n", motor::name(r));
    blink(5, 60);
    return false;
  }
  backOff(+1);
  motor::setCounts(0);
  LOG("CAL 2/2: to the closed end (button = the curtain is closed here)\n");
  r = runSegment(far, tune::CRUISE_MV, tune::MAX_MOVE_MS);
  bool marked = r == R::Stopped && motor::stoppedByButton();
  if (endFelt(r)) backOff(-1);
  int32_t travel = motor::counts();
  if ((!endFelt(r) && !marked) || travel < core::mmToCounts(tune::MIN_TRAVEL_MM)) {
    finishMove(r, by, -1);
    LOG("CAL failed at the closed end: %s after %.0f mm\n", motor::name(r), core::countsToMm(travel));
    blink(5, 60);
    return false;
  }
  cfg.travel = travel;
  store::saveMotion();
  finishMove(R::Reached, by, -1);
  LOG("CAL done: travel %.0f mm\n", core::countsToMm(travel));
  blink(2, 300);
  return true;
}

void runCommand(const core::Reply& rep) {
  switch (rep.command) {
    case core::Command::Open: moveTo(100, Source::Hub); break;
    case core::Command::Close: moveTo(0, Source::Hub); break;
    case core::Command::Goto: moveTo(rep.arg, Source::Hub); break;
    case core::Command::Calibrate: calibrate(Source::Hub); break;
    default: break;  // Stop only means something during a move
  }
}

// ---------------------------------------------------------------- one wake-up's work
void measure() {
  g_vbat = power::vbatMv();
  g_panel = power::panelMv();
  g_temp = power::chipC();
  g_cell = power::cellC();
  g_charging = power::charging();
  rtc.battery = (uint8_t)core::batteryState(battery(), g_vbat);
  // The cell's own sensor works only while the panel powers the charger, which is also the only time it can charge.
  rtc.chargeBlocked = core::chargeBlocked(rtc.chargeBlocked, isnan(g_cell) ? g_temp : g_cell);
  power::blockCharge(rtc.chargeBlocked);  // too hot or too cold for the cell: charging off
}

void lightTrigger() {
  int step = core::lightStep(rtc.light, g_panel);
  if (step > 0 && cfg.dawnPercent >= 0) moveTo(cfg.dawnPercent, Source::Light);
  if (step < 0 && cfg.duskPercent >= 0) moveTo(cfg.duskPercent, Source::Light);
}

void runSchedule() {
  if (!hub::clockValid() || !cfg.schedCount) return;
  time_t t = time(nullptr);
  time_t after = rtc.lastScheduleCheck;
  if (!after || t - after > (time_t)tune::SCHEDULE_CATCHUP_S) after = t - tune::SCHEDULE_CATCHUP_S;
  rtc.lastScheduleCheck = (uint32_t)t;  // before the move: a reset during it must not repeat it
  int i = core::dueEntry(cfg.sched, cfg.schedCount, after, t);
  if (i >= 0) moveTo(cfg.sched[i].percent, Source::Schedule);
}

bool hubDue() { return cfg.ssid.length() && now() >= rtc.nextHubAt; }

void planHub(bool ok) {
  uint32_t period = cfg.paired ? cfg.pollS : (hub::clockValid() ? tune::CLOCK_ONLY_S : 600);
  if (battery() == core::Battery::Low && period < tune::LOW_POLL_S) period = tune::LOW_POLL_S;
  if (battery() == core::Battery::Critical) period = tune::CRITICAL_POLL_S;
  if (!ok && rtc.hubFails > 3 && period < 900) period = 900;  // hub or Wi-Fi gone: do not drain the cell retrying
  rtc.nextHubAt = core::nextSlot(now(), period);
}

// Waits; false if the button was pressed meanwhile (= cancel).
bool waitOrButton(uint32_t ms) {
  uint32_t t0 = millis();
  while (millis() - t0 < ms) {
    if (g_buttonArmed && digitalRead(pin::BUTTON) == LOW) {
      g_buttonArmed = false;  // this press is used up
      return false;
    }
    delay(20);
  }
  return true;
}

void hubCycle() {
  bool ok = false;
  rtc.nextHubAt = now() + 600;  // if the radio makes the supply dip and the chip restarts: no retry right away
  if (hub::wifiUp(tune::WIFI_TIMEOUT_MS)) {
    if (!cfg.paired) {
      ok = hub::ntp(6000);  // no hub: only the time, for the schedule
    } else {
      for (int round = 0; round < 4; round++) {  // each command's result is reported, which may bring the next
        core::Reply rep;
        if (!talk("idle", &rep)) break;
        ok = g_hubLive = true;
        applySettings(rep);
        if (rep.command == core::Command::None || rep.commandId == rtc.lastCommandId) break;
        rtc.lastCommandId = rep.commandId;
        store::saveCommandId();  // before the move: if the supply dips and the chip restarts, the command is not run again
        uint32_t wait = core::waitFor(rep.at, now());
        LOG("HUB command %u (id %lu), in %lu s\n", (unsigned)rep.command, (unsigned long)rep.commandId,
            (unsigned long)wait);
        if (waitOrButton(wait * 1000)) runCommand(rep);  // a pair gets the same start second
      }
    }
  }
  g_hubLive = false;
  hub::wifiDown();
  rtc.hubFails = ok ? 0 : rtc.hubFails + 1;
  planHub(ok);
}

void cycle() {
  measure();
  lightTrigger();
  runSchedule();
  if (hubDue()) hubCycle();
  g_cycled = true;
  g_lastCycle = millis();
}

// Short press: move the other way than last time (a press during a move stops it). Held 4 s: calibrate.
void handleButton(bool wokeTheChip) {
  g_buttonArmed = false;
  if (wokeTheChip && digitalRead(pin::BUTTON) == HIGH && core::tooManyGhosts(rtc.ghosts, now())) {
    LOG("too many wake-ups by the button pin: ignored for an hour\n");
    rtc.buttonMuteUntil = now() + 3600;
    return;
  }
  uint32_t t0 = millis();
  while (digitalRead(pin::BUTTON) == LOW && millis() - t0 < 6000) {
    delay(10);
    if (millis() - t0 >= 4000) led(true);
  }
  led(false);
  if (digitalRead(pin::BUTTON) == LOW) {  // still down after 6 s: jammed, not a press
    rtc.buttonStuck = true;
    return;
  }
  uint32_t held = millis() - t0 + (wokeTheChip ? 300 : 0);  // the chip needed a moment to start
  core::Press press = core::classifyPress(held);
  if (press == core::Press::Long) {
    calibrate(Source::Button);
  } else if (press == core::Press::Short) {
    int percent = rtc.lastDirection ? (rtc.lastDirection > 0 ? 0 : 100) : (percentNow() >= 50 ? 0 : 100);
    rtc.buttonEvents++;
    store::saveButtonEvents();
    rtc.lastButtonPercent = (uint8_t)percent;
    rtc.lastButtonAt = now();
    moveTo(percent, Source::Button);
    g_reportAt = millis() + 3000;  // then tell the hub, which passes it to the other robot of the pair
    if (!g_reportAt) g_reportAt = 1;
  }
}

void sleepNow() {
  rtc.counts = motor::counts();  // before the encoder loses its supply: its falling lines could count
  motor::off();
  uint32_t t = now();
  uint32_t wakeAt = core::nextSlot(t, tune::HOUSEKEEP_S);
  if (cfg.ssid.length() && rtc.nextHubAt > t && rtc.nextHubAt < wakeAt) wakeAt = rtc.nextHubAt;
  if (hub::clockValid() && cfg.schedCount) {
    time_t s = core::nextEntryTime(cfg.sched, cfg.schedCount, (time_t)t);
    if (s && (uint32_t)s < wakeAt) wakeAt = (uint32_t)s;
  }
  uint32_t secs = wakeAt - t + 1;  // one second late rather than early: the slot's work is then due
  // Critical: save energy, but in daylight keep the 5 min rhythm, because that is when the cell charges and may get too hot.
  if (battery() == core::Battery::Critical) secs = g_panel >= core::LIGHT_OFF_MV ? tune::HOUSEKEEP_S : tune::LOW_POLL_S;
  LOG("SLEEP %lu s\n", (unsigned long)secs);
  if (console::plugged()) Serial.flush();
  led(false);
  gpio_num_t button = (gpio_num_t)pin::BUTTON;
  esp_sleep_enable_timer_wakeup((uint64_t)secs * 1000000ULL);
  esp_sleep_pd_config(ESP_PD_DOMAIN_RTC_PERIPH, ESP_PD_OPTION_ON);  // keeps the button's pull-up alive
  rtc_gpio_init(button);
  rtc_gpio_set_direction(button, RTC_GPIO_MODE_INPUT_ONLY);
  rtc_gpio_pulldown_dis(button);
  if (digitalRead(pin::BUTTON) == LOW) {  // jammed: it would wake the chip at once, and its pull-up would cost 70 uA
    rtc.buttonStuck = true;
    rtc_gpio_pullup_dis(button);
  } else {
    rtc_gpio_pullup_en(button);
    if (now() >= rtc.buttonMuteUntil) esp_sleep_enable_ext1_wakeup_io(1ULL << pin::BUTTON, ESP_EXT1_WAKEUP_ANY_LOW);
  }
  esp_deep_sleep_start();
}

// ---------------------------------------------------------------- console
void printStatus() {
  time_t t = time(nullptr);
  struct tm local;
  localtime_r(&t, &local);
  char when[32] = "not set";
  if (hub::clockValid()) strftime(when, sizeof when, "%Y-%m-%d %H:%M:%S", &local);
  Serial.printf("%s  wake: %s\n", FW_VERSION, g_wake);
  Serial.printf("position  %d %% open, %ld counts (%.0f mm from the open end)\n", percentNow(), (long)motor::counts(),
                core::countsToMm(motor::counts()));
  Serial.printf("travel    %.0f mm%s  invert %d  encflip %d\n", core::countsToMm(cfg.travel),
                cfg.travel > 0 ? "" : " (not calibrated)", cfg.invert, cfg.encFlip);
  Serial.printf("battery   %u mV (%s)  panel %u mV  %s  chip %.1f degC  cell %.1f degC  charging %s\n", (unsigned)g_vbat,
                batteryName(battery()), (unsigned)g_panel, rtc.light.day ? "day" : "night", g_temp, g_cell,
                rtc.chargeBlocked ? "blocked (temperature)" : g_charging ? "yes" : "no");
  Serial.printf("last move %s by %s  brownouts %u\n", motor::name((R)rtc.lastResult), sourceName(rtc.lastSource),
                (unsigned)rtc.brownouts);
  Serial.printf("clock     %s  tz %s\n", when, cfg.tz.c_str());
  Serial.printf("wifi      %s  hub %s  every %u s  fails %u\n", cfg.ssid.length() ? cfg.ssid.c_str() : "not set",
                cfg.paired ? cfg.device.c_str() : "not paired", (unsigned)cfg.pollS, (unsigned)rtc.hubFails);
  Serial.printf("dawn %d  dusk %d  (-1 = off)  schedule v%u:\n", cfg.dawnPercent, cfg.duskPercent,
                (unsigned)cfg.schedVersion);
  for (size_t i = 0; i < cfg.schedCount; i++) {
    char days[8];
    for (int d = 0; d < 7; d++) days[d] = (cfg.sched[i].days >> d) & 1 ? "MTWTFSS"[d] : '-';
    days[7] = 0;
    Serial.printf("  %u: %s %02u:%02u -> %u %%\n", (unsigned)i, days, cfg.sched[i].minute / 60, cfg.sched[i].minute % 60,
                  (unsigned)cfg.sched[i].percent);
  }
}

void printHelp() {
  Serial.print(
      "open | close | goto <0-100> | stop (or 's' during a move) | cal | jog <mm, + = towards closed>\n"
      "status | sync | sleep | time\n"
      "invert [0|1] | encflip [0|1] | zero | travel <mm>\n"
      "wifi <ssid> [password] | hub <host> <port> <curtain-id> <64 hex key> | poll <seconds> | tz <posix zone>\n"
      "sched list | sched clear | sched add <all|weekdays|weekend|MTWTFSS as 0/1> <hh:mm> <0-100>\n"
      "dawn <0-100|off> | dusk <0-100|off> | vbat <mV on a meter> | factory\n");
}

bool parsePercent(const char* s, int* out) {
  char* end = nullptr;
  long v = strtol(s, &end, 10);
  if (end == s || *end || v < 0 || v > 100) return false;
  *out = (int)v;
  return true;
}

bool parseDays(const char* s, uint8_t* out) {
  if (!strcmp(s, "all")) return *out = 0x7F, true;
  if (!strcmp(s, "weekdays")) return *out = 0x1F, true;
  if (!strcmp(s, "weekend")) return *out = 0x60, true;
  if (strlen(s) != 7) return false;
  uint8_t mask = 0;
  for (int d = 0; d < 7; d++) {
    if (s[d] == '1') mask |= (uint8_t)(1 << d);
    else if (s[d] != '0') return false;
  }
  *out = mask;
  return mask != 0;
}

bool flag(int argc, char** argv, bool was) { return argc > 1 ? atoi(argv[1]) != 0 : !was; }

void command(int argc, char** argv) {
  const char* c = argv[0];
  int pct = 0;
  if (!strcmp(c, "help") || !strcmp(c, "?")) {
    printHelp();
  } else if (!strcmp(c, "status")) {
    measure();
    printStatus();
  } else if (!strcmp(c, "open")) {
    moveTo(100, Source::Console);
  } else if (!strcmp(c, "close")) {
    moveTo(0, Source::Console);
  } else if (!strcmp(c, "goto") && argc > 1 && parsePercent(argv[1], &pct)) {
    moveTo(pct, Source::Console);
  } else if (!strcmp(c, "stop") || !strcmp(c, "s")) {
    motor::stop();
  } else if (!strcmp(c, "cal")) {
    calibrate(Source::Console);
  } else if (!strcmp(c, "jog") && argc > 1) {
    float mm = constrain((float)atof(argv[1]), -500.0f, 500.0f);
    int32_t by = core::mmToCounts(mm);
    motor::clearStop();
    R r = runSegment(motor::counts() + by, tune::CRUISE_MV, timeLimit(by));
    finishMove(r, Source::Console, by < 0 ? 1 : -1);
  } else if (!strcmp(c, "invert")) {
    cfg.invert = flag(argc, argv, cfg.invert);
    motor::setDirection(cfg.invert, cfg.encFlip);
    store::saveMotion();
    Serial.printf("invert %d\n", cfg.invert);
  } else if (!strcmp(c, "encflip")) {
    cfg.encFlip = flag(argc, argv, cfg.encFlip);
    motor::setDirection(cfg.invert, cfg.encFlip);
    store::saveMotion();
    Serial.printf("encflip %d\n", cfg.encFlip);
  } else if (!strcmp(c, "zero")) {
    motor::setCounts(0);
    rtc.counts = 0;
    store::savePosition();
    Serial.println("this is now the open end");
  } else if (!strcmp(c, "travel") && argc > 1) {
    cfg.travel = core::mmToCounts(constrain((float)atof(argv[1]), 0.0f, tune::MAX_TRAVEL_MM));
    store::saveMotion();
    Serial.printf("travel %.0f mm\n", core::countsToMm(cfg.travel));
  } else if (!strcmp(c, "wifi") && argc > 1) {
    store::saveWifi(argv[1], argc > 2 ? argv[2] : "");
    rtc.nextHubAt = 0;
    Serial.println("wifi saved; 'sync' to try it");
  } else if (!strcmp(c, "hub") && argc == 5) {
    bool ok = store::saveHub(argv[1], (uint16_t)atoi(argv[2]), argv[3], argv[4]);
    hub::forgetKey();
    rtc.nextHubAt = 0;
    Serial.println(ok ? "hub saved; 'sync' to try it" : "refused: hub <host> <port> <curtain-id> <64 hex key>");
  } else if (!strcmp(c, "poll") && argc > 1) {
    cfg.pollS = (uint16_t)constrain(atoi(argv[1]), 30, 3600);
    store::saveGeneral();
    planHub(true);
    Serial.printf("hub every %u s\n", (unsigned)cfg.pollS);
  } else if (!strcmp(c, "tz") && argc > 1) {
    cfg.tz = argv[1];
    store::saveGeneral();
    setenv("TZ", cfg.tz.c_str(), 1);
    tzset();
    Serial.printf("tz %s\n", cfg.tz.c_str());
  } else if (!strcmp(c, "sched") && argc > 1 && !strcmp(argv[1], "list")) {
    printStatus();
  } else if (!strcmp(c, "sched") && argc > 1 && !strcmp(argv[1], "clear")) {
    cfg.schedCount = 0;
    store::saveSchedule();
    Serial.println("schedule cleared");
  } else if (!strcmp(c, "sched") && argc == 5 && !strcmp(argv[1], "add")) {
    core::Entry e = {};
    int h = -1, m = -1;
    bool ok = parseDays(argv[2], &e.days) && sscanf(argv[3], "%d:%d", &h, &m) == 2 && h >= 0 && h < 24 && m >= 0 &&
              m < 60 && parsePercent(argv[4], &pct) && cfg.schedCount < core::MAX_ENTRIES;
    if (ok) {
      e.minute = (uint16_t)(h * 60 + m);
      e.percent = (uint8_t)pct;
      cfg.sched[cfg.schedCount++] = e;
      store::saveSchedule();
    }
    Serial.println(ok ? "added" : "refused: sched add <all|weekdays|weekend|0101010> <hh:mm> <0-100>, 8 entries at most");
  } else if ((!strcmp(c, "dawn") || !strcmp(c, "dusk")) && argc > 1) {
    int8_t v = -1;
    if (parsePercent(argv[1], &pct)) v = (int8_t)pct;
    (c[1] == 'a' ? cfg.dawnPercent : cfg.duskPercent) = v;
    store::saveGeneral();
    Serial.printf("dawn %d  dusk %d\n", cfg.dawnPercent, cfg.duskPercent);
  } else if (!strcmp(c, "vbat") && argc > 1) {
    uint32_t real = (uint32_t)atoi(argv[1]), raw = (uint32_t)power::vbatMv() * 1000 / cfg.vbatCal;
    if (real >= 2500 && real <= 4500 && raw > 1000) {
      cfg.vbatCal = (uint16_t)constrain(real * 1000 / raw, 800UL, 1250UL);
      store::saveGeneral();
    }
    Serial.printf("battery reading x %u / 1000 -> %u mV\n", (unsigned)cfg.vbatCal, (unsigned)power::vbatMv());
  } else if (!strcmp(c, "time")) {
    printStatus();
  } else if (!strcmp(c, "sync")) {
    measure();
    hubCycle();
    Serial.printf("clock %s, hub fails %u\n", hub::clockValid() ? "set" : "not set", (unsigned)rtc.hubFails);
  } else if (!strcmp(c, "sleep")) {
    g_forceSleep = true;
  } else if (!strcmp(c, "factory")) {
    store::factoryReset();
    Serial.println("settings erased; restarting");
    Serial.flush();
    ESP.restart();
  } else {
    Serial.println("? ('help' lists the commands)");
  }
}

}  // namespace

void setup() {
  pinMode(pin::LED, OUTPUT);
  led(false);
  rtc_gpio_deinit((gpio_num_t)pin::BUTTON);  // it was the wake-up pin while the chip slept
  pinMode(pin::BUTTON, INPUT_PULLUP);
  Serial.begin(115200);
  bool cold = store::begin();
  setenv("TZ", cfg.tz.c_str(), 1);
  tzset();
  power::begin();
  motor::begin(rtc.counts, cfg.invert, cfg.encFlip);
  esp_sleep_wakeup_cause_t cause = esp_sleep_get_wakeup_cause();
  bool byButton = cause == ESP_SLEEP_WAKEUP_EXT1;
  g_wake = byButton ? "button" : cause == ESP_SLEEP_WAKEUP_TIMER ? "timer" : "power-on";
  measure();
  if (esp_reset_reason() == ESP_RST_BROWNOUT) {
    // The supply dipped (weak cell + motor or radio). Do not repeat at once what caused it.
    store::countBrownout();
    rtc.lastScheduleCheck = now();
    rtc.nextHubAt = now() + 900;
  }
  if (cold) {
    rtc.light.day = g_panel >= core::LIGHT_ON_MV;  // no "dawn" just because the robot was switched on in daylight
    stayAwake(tune::SETUP_AWAKE_MS);
    blink(2, 100);
  }
  if (digitalRead(pin::BUTTON) == HIGH) rtc.buttonStuck = false;
  if (byButton || (digitalRead(pin::BUTTON) == LOW && !rtc.buttonStuck)) {
    handleButton(byButton);
    stayAwake(tune::BUTTON_AWAKE_MS);
  }
}

void loop() {
  if (console::poll(command)) stayAwake(5 * 60000);
  if (digitalRead(pin::BUTTON) == HIGH) {
    g_buttonArmed = true;
    rtc.buttonStuck = false;
  } else if (g_buttonArmed && !rtc.buttonStuck) {
    handleButton(false);
    stayAwake(tune::BUTTON_AWAKE_MS);
  }
  if (g_reportAt && (int32_t)(millis() - g_reportAt) >= 0) {
    g_reportAt = 0;
    if (cfg.paired && battery() != core::Battery::Critical) hubCycle();
  }
  if (!g_cycled || millis() - g_lastCycle > 30000) cycle();
  bool stay = g_reportAt || (int32_t)(g_awakeUntil - millis()) > 0 || console::plugged();
  if (g_forceSleep || !stay) sleepNow();
  delay(10);
}
