// Host test of src/core.h:  ./test/run.sh
#include <cstdio>
#include <cstdlib>
#include <cstring>

#include "../src/core.h"

using namespace core;

static int g_failed = 0, g_checks = 0;
#define CHECK(x)                                                    \
  do {                                                              \
    g_checks++;                                                     \
    if (!(x)) {                                                     \
      g_failed++;                                                   \
      printf("FAIL %s:%d  %s\n", __FILE__, __LINE__, #x);           \
    }                                                               \
  } while (0)

static time_t at(int y, int mo, int d, int h, int mi) {
  struct tm t = {};
  t.tm_year = y - 1900;
  t.tm_mon = mo - 1;
  t.tm_mday = d;
  t.tm_hour = h;
  t.tm_min = mi;
  t.tm_isdst = -1;
  return mktime(&t);
}

// A simulated move: `speed(ms)` gives counts per second at each moment.
template <typename F>
static MoveGuard::Verdict simulate(int dir, int totalMs, F speed, int* stoppedAtMs = nullptr) {
  MoveGuard g;
  double pos = 1000;
  g.start((int32_t)pos, dir);
  for (int ms = 10; ms <= totalMs; ms += 10) {
    pos += speed(ms) * 0.010;
    auto v = g.feed((int32_t)pos);
    if (v != MoveGuard::Verdict::Ok) {
      if (stoppedAtMs) *stoppedAtMs = ms;
      return v;
    }
  }
  return MoveGuard::Verdict::Ok;
}

int main() {
  // geometry and percent
  CHECK(mmToCounts(71.0f) == (int32_t)lroundf(COUNTS_PER_REV));
  CHECK(fabsf(countsToMm(mmToCounts(1000.0f)) - 1000.0f) < 0.05f);
  CHECK(countsForPercent(100, 50000) == 0);
  CHECK(countsForPercent(0, 50000) == 50000);
  CHECK(countsForPercent(50, 50000) == 25000);
  CHECK(countsForPercent(130, 50000) == 0 && countsForPercent(-5, 50000) == 50000);
  CHECK(percentForCounts(0, 50000) == 100 && percentForCounts(50000, 50000) == 0);
  CHECK(percentForCounts(-300, 50000) == 100 && percentForCounts(60000, 50000) == 0);
  CHECK(percentForCounts(12500, 50000) == 75);
  CHECK(percentForCounts(100, 0) == 0);
  for (int p = 0; p <= 100; p++) CHECK(percentForCounts(countsForPercent(p, 50377), 50377) == p);

  // PWM duty tracks the battery
  CHECK(dutyPermille(4200, 3600) == 857);
  CHECK(dutyPermille(3600, 3600) == 1000 && dutyPermille(3300, 3600) == 1000 && dutyPermille(0, 3600) == 1000);

  // move guard
  using V = MoveGuard::Verdict;
  int ms = 0;
  CHECK(simulate(1, 5000, [](int) { return 2500.0; }) == V::Ok);                          // steady run
  CHECK(simulate(-1, 5000, [](int) { return -2500.0; }) == V::Ok);                        // steady run the other way
  CHECK(simulate(1, 5000, [](int) { return 0.0; }, &ms) == V::Stalled && ms == 500);      // never starts
  CHECK(simulate(1, 5000, [](int t) { return t < 2000 ? 2500.0 : 0.0; }, &ms) == V::Stalled && ms >= 2240 && ms <= 2300);
  CHECK(simulate(1, 5000, [](int t) { return t < 2000 ? 2500.0 : 700.0; }, &ms) == V::Blocked && ms >= 2300 && ms <= 2450);  // slipping
  CHECK(simulate(1, 9000, [](int t) { return t < 2000 ? 2900.0 : 1900.0; }) == V::Ok);    // curtain load comes on: 66 %
  CHECK(simulate(1, 9000, [](int t) { return 2900.0 - t * 0.1; }) == V::Ok);              // load grows slowly to 69 %
  CHECK(simulate(1, 5000, [](int t) { return t < 250 ? 2500.0 * t / 250 : 2500.0; }) == V::Ok);  // soft start
  CHECK(simulate(1, 5000, [](int) { return -2500.0; }, &ms) == V::WrongWay && ms <= 100);
  CHECK(simulate(1, 5000, [](int t) { return t > 1000 && t < 1150 ? 0.0 : 2500.0; }) == V::Ok);  // 150 ms snag passes

  // absolute floor: a roller that slips from the first moment has no faster speed to compare with
  {
    GuardConfig c;
    c.floorSpeed = 1180;
    auto run = [&](double cps) {
      MoveGuard g;
      double pos = 0;
      g.start(0, 1, c);
      for (int t = 10; t <= 5000; t += 10) {
        pos += cps * 0.010;
        auto v = g.feed((int32_t)pos);
        if (v != V::Ok) return v;
      }
      return V::Ok;
    };
    CHECK(run(800) == V::Blocked && run(1760) == V::Ok && run(0) == V::Stalled);
  }

  // cell temperature from the charger's sensor pin: 38 uA through 10 k / B 3435
  CHECK(isnan(ntcTempC(0)) && isnan(ntcTempC(39)));
  CHECK(fabsf(ntcTempC(380) - 25.0f) < 0.1f);
  CHECK(fabsf(ntcTempC(184) - 45.0f) < 1.0f && fabsf(ntcTempC(115) - 60.0f) < 1.0f);  // 0.115 V = the charger's own hot limit
  CHECK(fabsf(ntcTempC(1008) - 2.0f) < 1.0f);                                         // 1.0075 V = its cold limit
  CHECK(chargeBlocked(false, ntcTempC(2500)));                                        // broken wire: charging off

  // too many wake-ups with the button already up
  {
    Ghosts g = {};
    CHECK(!tooManyGhosts(g, 1000) && !tooManyGhosts(g, 1040) && !tooManyGhosts(g, 1080) && !tooManyGhosts(g, 1120));
    CHECK(tooManyGhosts(g, 1160));
    CHECK(!tooManyGhosts(g, 1601));  // ten minutes later it starts over
    CHECK(!tooManyGhosts(g, 50));    // clock set back: starts over, no trap
  }

  // battery states with hysteresis
  using B = Battery;
  CHECK(batteryState(B::Normal, 3900) == B::Normal);
  CHECK(batteryState(B::Normal, 3499) == B::Low);
  CHECK(batteryState(B::Low, 3550) == B::Low);
  CHECK(batteryState(B::Low, 3600) == B::Normal);
  CHECK(batteryState(B::Low, 3349) == B::Critical);
  CHECK(batteryState(B::Normal, 3300) == B::Critical);
  CHECK(batteryState(B::Critical, 3440) == B::Critical);
  CHECK(batteryState(B::Critical, 3450) == B::Low);
  CHECK(batteryState(B::Critical, 3700) == B::Normal);

  // charge temperature gate: 0..45 degC, back on 3 degC inside
  CHECK(!chargeBlocked(false, 25.0f) && !chargeBlocked(false, 44.9f) && !chargeBlocked(false, 0.1f));
  CHECK(chargeBlocked(false, 45.0f) && chargeBlocked(false, 60.0f) && chargeBlocked(false, 0.0f) && chargeBlocked(false, -5.0f));
  CHECK(chargeBlocked(true, 43.0f) && !chargeBlocked(true, 42.0f));
  CHECK(chargeBlocked(true, 2.0f) && !chargeBlocked(true, 3.0f));

  // daylight
  Light l = {false, 0};
  CHECK(lightStep(l, 1000) == 0 && lightStep(l, 4000) == 0 && lightStep(l, 4000) == 1 && l.day);
  CHECK(lightStep(l, 2000) == 0);                      // between the limits: stays day
  CHECK(lightStep(l, 1000) == 0 && lightStep(l, 2000) == 0 && lightStep(l, 1000) == 0);  // one dip is not night
  CHECK(lightStep(l, 500) == -1 && !l.day);
  CHECK(lightStep(l, 3000) == 0 && lightStep(l, 3000) == 0 && !l.day);                   // below the on limit

  // slots
  CHECK(nextSlot(1000, 300) == 1200 && nextSlot(1200, 300) == 1500 && nextSlot(1199, 300) == 1200);
  CHECK(nextSlot(5, 0) == 6);

  // schedule, plain UTC. 2026-12-21 is a Monday.
  setenv("TZ", "UTC0", 1);
  tzset();
  const uint8_t WEEKDAYS = 0x1F, WEEKEND = 0x60, ALL = 0x7F;
  Entry e[] = {{WEEKDAYS, 7 * 60 + 30, 100}, {ALL, 21 * 60, 0}, {WEEKEND, 9 * 60 + 30, 100}};
  time_t when = 0;
  CHECK(entryTime(e[0], at(2026, 12, 21, 12, 0), 0) == at(2026, 12, 21, 7, 30));
  CHECK(entryTime(e[0], at(2026, 12, 21, 12, 0), 5) == 0);  // Saturday
  CHECK(entryTime(e[2], at(2026, 12, 21, 12, 0), 5) == at(2026, 12, 26, 9, 30));
  CHECK(dueEntry(e, 3, at(2026, 12, 21, 7, 25), at(2026, 12, 21, 7, 30), &when) == 0 && when == at(2026, 12, 21, 7, 30));
  CHECK(dueEntry(e, 3, at(2026, 12, 21, 7, 30), at(2026, 12, 21, 7, 35)) == -1);   // fired once only
  CHECK(dueEntry(e, 3, at(2026, 12, 21, 7, 20), at(2026, 12, 21, 7, 29)) == -1);
  CHECK(dueEntry(e, 3, at(2026, 12, 26, 7, 25), at(2026, 12, 26, 7, 35)) == -1);   // Saturday: weekday entry silent
  CHECK(dueEntry(e, 3, at(2026, 12, 26, 9, 25), at(2026, 12, 26, 9, 35)) == 2);
  CHECK(dueEntry(e, 3, at(2026, 12, 21, 20, 58), at(2026, 12, 22, 0, 3)) == 1);    // window across midnight
  Entry both[] = {{ALL, 8 * 60, 100}, {ALL, 8 * 60 + 2, 0}};
  CHECK(dueEntry(both, 2, at(2026, 12, 21, 7, 55), at(2026, 12, 21, 8, 5)) == 1);  // two missed: the later wins
  CHECK(nextEntryTime(e, 3, at(2026, 12, 21, 6, 0)) == at(2026, 12, 21, 7, 30));
  CHECK(nextEntryTime(e, 3, at(2026, 12, 21, 7, 30)) == at(2026, 12, 21, 21, 0));
  CHECK(nextEntryTime(e, 3, at(2026, 12, 25, 21, 0)) == at(2026, 12, 26, 9, 30));
  CHECK(nextEntryTime(e, 0, at(2026, 12, 21, 6, 0)) == 0);
  Entry mondayOnly[] = {{0x01, 6 * 60, 100}};
  CHECK(nextEntryTime(mondayOnly, 1, at(2026, 12, 21, 6, 0)) == at(2026, 12, 28, 6, 0));  // a full week ahead

  // schedule across a daylight-saving change (central Europe: clocks go forward 2027-03-28 at 02:00)
  setenv("TZ", "CET-1CEST,M3.5.0,M10.5.0/3", 1);
  tzset();
  Entry morning[] = {{ALL, 7 * 60, 100}};
  time_t sat = at(2027, 3, 27, 7, 0), sun = at(2027, 3, 28, 7, 0);
  CHECK(sun - sat == 23 * 3600);  // the day is one hour short
  CHECK(nextEntryTime(morning, 1, sat) == sun);
  CHECK(dueEntry(morning, 1, sun - 300, sun) == 0);
  setenv("TZ", "UTC0", 1);
  tzset();

  // hub reply
  uint8_t raw[REPLY_MAX] = {};
  raw[0] = 1;
  const uint64_t clock = 1797768000123ULL;
  for (int i = 0; i < 8; i++) raw[1 + i] = (uint8_t)(clock >> (56 - 8 * i));
  raw[9] = 4;                                                     // goto
  raw[10] = 35;
  raw[11] = 0x00, raw[12] = 0x01, raw[13] = 0xE2, raw[14] = 0x40;  // id 123456
  raw[15] = 0x6B, raw[16] = 0x27, raw[17] = 0x9A, raw[18] = 0x80;
  raw[19] = 0x01, raw[20] = 0x2C;                                 // 300 s
  raw[21] = 7, raw[22] = 2;
  raw[23] = 0x1F, raw[24] = 0x01, raw[25] = 0xC2, raw[26] = 100;  // weekdays 07:30 open
  raw[27] = 0x7F, raw[28] = 0x04, raw[29] = 0xEC, raw[30] = 0;    // daily 21:00 close
  Reply r;
  CHECK(parseReply(raw, 31, &r));
  CHECK(r.flags == 1 && r.clockMs == clock && r.command == Command::Goto && r.arg == 35 && r.commandId == 123456);
  CHECK(r.at == 0x6B279A80u && r.pollS == 300 && r.schedVersion == 7 && r.schedCount == 2);
  CHECK(r.sched[0].days == 0x1F && r.sched[0].minute == 450 && r.sched[0].percent == 100);
  CHECK(r.sched[1].days == 0x7F && r.sched[1].minute == 1260 && r.sched[1].percent == 0);
  CHECK(!parseReply(raw, 30, &r) && !parseReply(raw, 35, &r) && !parseReply(raw, 22, &r));  // wrong length
  raw[10] = 101;
  CHECK(!parseReply(raw, 31, &r));  // goto past 100 %
  raw[10] = 35, raw[9] = 6;
  CHECK(!parseReply(raw, 31, &r));  // unknown command
  raw[9] = 4, raw[28] = 0x05, raw[29] = 0xA0;
  CHECK(!parseReply(raw, 31, &r));  // minute 1440
  raw[28] = 0x04, raw[29] = 0xEC, raw[23] = 0x80;
  CHECK(!parseReply(raw, 31, &r));  // no weekday
  raw[23] = 0x1F, raw[22] = 9;
  CHECK(!parseReply(raw, 23 + 36, &r));  // too many entries
  uint8_t plain[REPLY_HEAD] = {};
  CHECK(parseReply(plain, REPLY_HEAD, &r) && r.command == Command::None && r.schedVersion == 0 && r.schedCount == 0);

  // run-at
  CHECK(waitFor(0, 1000) == 0 && waitFor(990, 1000) == 0 && waitFor(1015, 1000) == 15 && waitFor(1120, 1000) == 120);
  CHECK(waitFor(1121, 1000) == 0);

  // button
  CHECK(classifyPress(10) == Press::None && classifyPress(200) == Press::Short && classifyPress(1499) == Press::Short);
  CHECK(classifyPress(2500) == Press::None && classifyPress(4000) == Press::Long);

  printf("%d checks, %d failed\n", g_checks, g_failed);
  return g_failed ? 1 : 0;
}
