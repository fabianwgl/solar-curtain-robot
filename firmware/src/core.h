// Logic with no hardware in it, so the same file is tested on the Mac: test/run.sh.
#pragma once
#include <math.h>
#include <stddef.h>
#include <stdint.h>
#include <time.h>

namespace core {

// ---------------------------------------------------------------- geometry
constexpr float COUNTS_PER_REV = 12.0f * 297.92f;  // encoder edges per motor turn x gear ratio (Pololu #5199)
constexpr float MM_PER_REV = 71.0f;                // rod travel per roller turn: the rod rides about 11.3 mm from the axle [estimate]
constexpr float COUNTS_PER_MM = COUNTS_PER_REV / MM_PER_REV;

inline int32_t mmToCounts(float mm) { return (int32_t)lroundf(mm * COUNTS_PER_MM); }
inline float countsToMm(int32_t counts) { return (float)counts / COUNTS_PER_MM; }

// Position: 0 counts = open end, `travel` counts = closed end. Percent = how far open (100 = fully open).
inline int32_t countsForPercent(int percentOpen, int32_t travel) {
  if (percentOpen < 0) percentOpen = 0;
  if (percentOpen > 100) percentOpen = 100;
  return (int32_t)(((int64_t)travel * (100 - percentOpen) + 50) / 100);
}

inline int percentForCounts(int32_t counts, int32_t travel) {
  if (travel <= 0) return 0;
  if (counts < 0) counts = 0;
  if (counts > travel) counts = travel;
  return 100 - (int)(((int64_t)counts * 100 + travel / 2) / travel);
}

// PWM duty (per mille) that gives the motor `motorMv` from a supply of `supplyMv`.
inline uint16_t dutyPermille(uint16_t supplyMv, uint16_t motorMv) {
  if (supplyMv == 0 || supplyMv <= motorMv) return 1000;
  return (uint16_t)((uint32_t)motorMv * 1000 / supplyMv);
}

// ---------------------------------------------------------------- stall and obstacle detection
// Fed with the encoder count every tick. Two ways to notice the end of travel:
//  - stalled: the encoder stands still;
//  - blocked: the roller still turns (it slips on the rod) but far slower than it ran earlier in this move.
struct GuardConfig {
  uint16_t tickMs = 10;
  uint16_t graceMs = 500;        // spin-up: speed is not judged before this
  uint16_t stallMs = 250;        // no encoder edge for this long = stalled
  uint16_t blockMs = 300;        // slower than blockPercent of the best speed for this long = blocked
  uint8_t blockPercent = 40;     // [estimate] normal load change stays above 60 %, slipping drops below 35 %
  int32_t wrongWayCounts = 150;  // about 3 mm the wrong way: motor or encoder wired backwards
  int32_t floorSpeed = 0;        // counts/s; slower than this for blockMs = blocked, even if the move never ran faster
};

class MoveGuard {
 public:
  enum class Verdict : uint8_t { Ok, Stalled, Blocked, WrongWay };
  using Config = GuardConfig;

  void start(int32_t counts, int direction, const Config& c = Config()) {
    cfg_ = c;
    dir_ = direction >= 0 ? 1 : -1;
    start_ = last_ = counts;
    elapsed_ = still_ = slow_ = 0;
    speed_ = best_ = 0;
    filled_ = head_ = 0;
    for (int i = 0; i < WINDOW; i++) hist_[i] = counts;
  }

  Verdict feed(int32_t counts) {
    elapsed_ += cfg_.tickMs;
    int32_t old = hist_[head_];
    hist_[head_] = counts;
    head_ = (head_ + 1) % WINDOW;
    if (filled_ < WINDOW) filled_++;
    speed_ = (int32_t)((int64_t)(counts - old) * dir_ * 1000 / ((int32_t)filled_ * cfg_.tickMs));
    if ((int64_t)(counts - start_) * dir_ < -(int64_t)cfg_.wrongWayCounts) return Verdict::WrongWay;
    if (counts != last_) {
      still_ = 0;
      last_ = counts;
    } else {
      still_ += cfg_.tickMs;
    }
    if (elapsed_ < cfg_.graceMs) return Verdict::Ok;
    if (still_ >= cfg_.stallMs) return Verdict::Stalled;
    if (speed_ > best_) best_ = speed_;
    if (speed_ < cfg_.floorSpeed || (best_ > 0 && (int64_t)speed_ * 100 < (int64_t)best_ * cfg_.blockPercent)) {
      slow_ += cfg_.tickMs;
      if (slow_ >= cfg_.blockMs) return Verdict::Blocked;
    } else {
      slow_ = 0;
    }
    return Verdict::Ok;
  }

  int32_t speed() const { return speed_; }  // counts per second in the commanded direction
  int32_t best() const { return best_; }

 private:
  static constexpr int WINDOW = 10;  // ticks in the speed window
  Config cfg_;
  int dir_ = 1;
  int32_t start_ = 0, last_ = 0, speed_ = 0, best_ = 0;
  uint32_t elapsed_ = 0, still_ = 0, slow_ = 0;
  int32_t hist_[WINDOW] = {};
  uint8_t filled_ = 0, head_ = 0;
};

// ---------------------------------------------------------------- battery
enum class Battery : uint8_t { Normal = 0, Low = 1, Critical = 2 };
constexpr uint16_t LOW_MV = 3500;       // resting voltage: about 10-15 % left [estimate]
constexpr uint16_t CRITICAL_MV = 3450;  // about 5-10 % left: no more moves. 0.1 V of it is for the battery cable: docs/calculations.md, 7 [estimate]
constexpr uint16_t RECOVER_MV = 100;    // must rise this far above a limit before the state improves

inline Battery batteryState(Battery was, uint16_t mv) {
  if (mv < CRITICAL_MV) return Battery::Critical;
  switch (was) {
    case Battery::Normal: return mv < LOW_MV ? Battery::Low : Battery::Normal;
    case Battery::Low: return mv >= LOW_MV + RECOVER_MV ? Battery::Normal : Battery::Low;
    case Battery::Critical:
      if (mv >= LOW_MV + RECOVER_MV) return Battery::Normal;
      return mv >= CRITICAL_MV + RECOVER_MV ? Battery::Low : Battery::Critical;
  }
  return Battery::Normal;
}

// Li-ion cells may be charged between 0 and 45 degC only (cell datasheet). Outside: charging off, back on 3 degC inside.
constexpr float CHARGE_HOT_C = 45.0f, CHARGE_COLD_C = 0.0f, CHARGE_BACK_C = 3.0f;

inline bool chargeBlocked(bool was, float tempC) {
  if (was) return !(tempC >= CHARGE_COLD_C + CHARGE_BACK_C && tempC <= CHARGE_HOT_C - CHARGE_BACK_C);
  return tempC >= CHARGE_HOT_C || tempC <= CHARGE_COLD_C;
}

// Cell temperature from the 10 k / B 3435 NTC on the charger's TH pin, which feeds it 38 uA. NAN when the pin is near zero:
// no panel power, so no bias (and no charging from the panel either). A broken wire reads very cold = charging off.
constexpr float NTC_BIAS_UA = 38.0f;
inline float ntcTempC(uint32_t mv) {
  if (mv < 40) return NAN;
  float ohm = (float)mv * 1000.0f / NTC_BIAS_UA;
  return 1.0f / (1.0f / 298.15f + logf(ohm / 10000.0f) / 3435.0f) - 273.15f;
}

// ---------------------------------------------------------------- daylight from the panel voltage
constexpr uint16_t LIGHT_ON_MV = 3500, LIGHT_OFF_MV = 1500;  // [estimate]
constexpr uint8_t LIGHT_STREAK = 2;                          // readings in a row before day/night flips

struct Light {
  bool day;
  uint8_t streak;
};

// +1 when day starts, -1 when night starts, else 0.
inline int lightStep(Light& l, uint16_t panelMv) {
  bool day = l.day ? panelMv >= LIGHT_OFF_MV : panelMv >= LIGHT_ON_MV;
  if (day == l.day) {
    l.streak = 0;
    return 0;
  }
  if (++l.streak < LIGHT_STREAK) return 0;
  l.day = day;
  l.streak = 0;
  return day ? 1 : -1;
}

// ---------------------------------------------------------------- time slots and schedule
// Wake-ups are aligned to the wall clock, so two robots with the same interval talk to the hub in the same second.
inline uint32_t nextSlot(uint32_t now, uint32_t period) {
  if (!period) period = 1;
  return (now / period + 1) * period;
}

struct Entry {
  uint8_t days;     // bit 0 = Monday ... bit 6 = Sunday
  uint16_t minute;  // minute of the day, local time
  uint8_t percent;  // position to go to: 100 = open, 0 = closed
};
constexpr size_t MAX_ENTRIES = 8;

inline bool validEntry(const Entry& e) { return (e.days & 0x7F) && e.minute < 1440 && e.percent <= 100; }

// When entry `e` fires on the local day that is `dayOffset` days after the day of `ref`; 0 if not on that weekday.
inline time_t entryTime(const Entry& e, time_t ref, int dayOffset) {
  struct tm t;
  localtime_r(&ref, &t);
  t.tm_mday += dayOffset;
  t.tm_hour = e.minute / 60;
  t.tm_min = e.minute % 60;
  t.tm_sec = 0;
  t.tm_isdst = -1;
  time_t at = mktime(&t);  // also puts the date right and fills in the weekday
  if (at == (time_t)-1) return 0;
  int monday0 = (t.tm_wday + 6) % 7;
  return (e.days >> monday0) & 1 ? at : 0;
}

// Index of the latest entry that fires in (after, upTo], or -1.
inline int dueEntry(const Entry* e, size_t n, time_t after, time_t upTo, time_t* when = nullptr) {
  int best = -1;
  time_t bestAt = 0;
  for (size_t i = 0; i < n; i++) {
    for (int d = -1; d <= 0; d++) {
      time_t at = entryTime(e[i], upTo, d);
      if (at && at > after && at <= upTo && at >= bestAt) {
        best = (int)i;
        bestAt = at;
      }
    }
  }
  if (best >= 0 && when) *when = bestAt;
  return best;
}

// Time of the next entry after `now`; 0 if there is none.
inline time_t nextEntryTime(const Entry* e, size_t n, time_t now) {
  time_t best = 0;
  for (size_t i = 0; i < n; i++) {
    for (int d = 0; d <= 7; d++) {
      time_t at = entryTime(e[i], now, d);
      if (at > now && (!best || at < best)) best = at;
    }
  }
  return best;
}

// ---------------------------------------------------------------- hub reply (docs/hub-protocol.md)
enum class Command : uint8_t { None = 0, Open = 1, Close = 2, Stop = 3, Goto = 4, Calibrate = 5 };

struct Reply {
  uint8_t flags = 0;
  uint64_t clockMs = 0;      // the hub's clock, milliseconds since 1970
  Command command = Command::None;
  uint8_t arg = 0;           // Goto: percent open
  uint32_t commandId = 0;    // the robot reports the last id it handled, so a command runs once
  uint32_t at = 0;           // run at this second (0 = now): how a pair starts together
  uint16_t pollS = 0;        // new interval between hub contacts (0 = keep)
  uint8_t schedVersion = 0;  // 0 = no schedule in this reply
  uint8_t schedCount = 0;
  Entry sched[MAX_ENTRIES] = {};
};
constexpr size_t REPLY_HEAD = 23, REPLY_MAX = REPLY_HEAD + 4 * MAX_ENTRIES;

inline bool parseReply(const uint8_t* p, size_t n, Reply* r) {
  if (n < REPLY_HEAD) return false;
  r->flags = p[0];
  r->clockMs = 0;
  for (int i = 0; i < 8; i++) r->clockMs = r->clockMs << 8 | p[1 + i];
  if (p[9] > (uint8_t)Command::Calibrate) return false;
  r->command = (Command)p[9];
  r->arg = p[10];
  if (r->command == Command::Goto && r->arg > 100) return false;
  r->commandId = (uint32_t)p[11] << 24 | (uint32_t)p[12] << 16 | (uint32_t)p[13] << 8 | p[14];
  r->at = (uint32_t)p[15] << 24 | (uint32_t)p[16] << 16 | (uint32_t)p[17] << 8 | p[18];
  r->pollS = (uint16_t)(p[19] << 8 | p[20]);
  r->schedVersion = p[21];
  r->schedCount = p[22];
  if (r->schedCount > MAX_ENTRIES || n != REPLY_HEAD + 4 * (size_t)r->schedCount) return false;
  if (!r->schedVersion && r->schedCount) return false;
  for (size_t i = 0; i < r->schedCount; i++) {
    const uint8_t* q = p + REPLY_HEAD + 4 * i;
    r->sched[i] = Entry{q[0], (uint16_t)(q[1] << 8 | q[2]), q[3]};
    if (!validEntry(r->sched[i])) return false;
  }
  return true;
}

// Seconds to wait before running a command stamped `at`. Already past, or implausibly far ahead: run now.
constexpr uint32_t MAX_WAIT_S = 120;
inline uint32_t waitFor(uint32_t at, uint32_t now) {
  if (!at || at <= now) return 0;
  return at - now > MAX_WAIT_S ? 0 : at - now;
}

// ---------------------------------------------------------------- button
enum class Press : uint8_t { None, Short, Long };
inline Press classifyPress(uint32_t heldMs) {
  if (heldMs < 30) return Press::None;  // contact bounce
  if (heldMs < 1500) return Press::Short;
  return heldMs >= 4000 ? Press::Long : Press::None;
}


// Wake-ups by the button pin where the button was already up again. One quick tap looks like that, but so does noise on
// the pin. Returns true when there are too many in a short time: ignore the button for a while.
struct Ghosts {
  uint32_t since;
  uint8_t count;
};
constexpr uint32_t GHOST_WINDOW_S = 600;
constexpr uint8_t GHOST_MAX = 4;
inline bool tooManyGhosts(Ghosts& g, uint32_t now) {
  if (!g.count || now - g.since > GHOST_WINDOW_S) g = Ghosts{now, 0};
  if (g.count < 255) g.count++;
  return g.count > GHOST_MAX;
}

}  // namespace core
