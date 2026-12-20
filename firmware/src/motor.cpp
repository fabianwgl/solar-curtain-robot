#include "motor.h"

#include "config.h"
#include "core.h"
#include "driver/gpio.h"
#include "driver/pulse_cnt.h"
#include "pins.h"
#include "power.h"

namespace motor {
namespace {

constexpr uint32_t PWM_HZ = 20000;
constexpr uint8_t PWM_BITS = 10;
constexpr uint32_t TICK_MS = 10;

pcnt_unit_handle_t g_unit = nullptr;
int32_t g_offset = 0;
int g_sign = 1;          // encoder sign so that counts grow towards closed
bool g_invert = false;
TaskHandle_t g_task = nullptr;
Move g_move;
volatile bool g_busy = false, g_stop = false, g_byButton = false;
volatile Result g_result = Result::None;
volatile int32_t g_speed = 0;

int hardware() {
  int c = 0;
  pcnt_unit_get_count(g_unit, &c);
  return c;
}

void encoderBegin() {
  pcnt_unit_config_t unit = {};
  unit.low_limit = -30000;
  unit.high_limit = 30000;
  unit.flags.accum_count = 1;  // keeps counting past the limits
  ESP_ERROR_CHECK(pcnt_new_unit(&unit, &g_unit));
  pcnt_glitch_filter_config_t filter = {};
  filter.max_glitch_ns = 2000;
  ESP_ERROR_CHECK(pcnt_unit_set_glitch_filter(g_unit, &filter));
  pcnt_chan_config_t a = {};
  a.edge_gpio_num = pin::ENC_A;
  a.level_gpio_num = pin::ENC_B;
  pcnt_channel_handle_t chA = nullptr, chB = nullptr;
  ESP_ERROR_CHECK(pcnt_new_channel(g_unit, &a, &chA));
  pcnt_chan_config_t b = {};
  b.edge_gpio_num = pin::ENC_B;
  b.level_gpio_num = pin::ENC_A;
  ESP_ERROR_CHECK(pcnt_new_channel(g_unit, &b, &chB));
  // every edge of both channels counts: 12 per motor turn
  pcnt_channel_set_edge_action(chA, PCNT_CHANNEL_EDGE_ACTION_DECREASE, PCNT_CHANNEL_EDGE_ACTION_INCREASE);
  pcnt_channel_set_level_action(chA, PCNT_CHANNEL_LEVEL_ACTION_KEEP, PCNT_CHANNEL_LEVEL_ACTION_INVERSE);
  pcnt_channel_set_edge_action(chB, PCNT_CHANNEL_EDGE_ACTION_INCREASE, PCNT_CHANNEL_EDGE_ACTION_DECREASE);
  pcnt_channel_set_level_action(chB, PCNT_CHANNEL_LEVEL_ACTION_KEEP, PCNT_CHANNEL_LEVEL_ACTION_INVERSE);
  pcnt_unit_add_watch_point(g_unit, unit.low_limit);
  pcnt_unit_add_watch_point(g_unit, unit.high_limit);
  ESP_ERROR_CHECK(pcnt_unit_enable(g_unit));
  pcnt_unit_clear_count(g_unit);
  ESP_ERROR_CHECK(pcnt_unit_start(g_unit));
}

void drive(uint32_t permille) { ledcWrite(pin::MOT_ENABLE, permille * ((1u << PWM_BITS) - 1) / 1000); }

void holdLow(uint8_t p, bool hold) {
  gpio_num_t g = (gpio_num_t)p;
  pinMode(p, OUTPUT);
  digitalWrite(p, LOW);
  if (hold) gpio_hold_en(g);
  else gpio_hold_dis(g);
}

Result runMove(const Move& m) {
  if (g_stop) return Result::Stopped;
  digitalWrite(pin::DRV_VCC, HIGH);  // the driver's logic supply: it wakes with it
  vTaskDelay(pdMS_TO_TICKS(5));
  int32_t from = counts();
  int dir = m.target >= from ? 1 : -1;
  digitalWrite(pin::MOT_PHASE, (dir > 0) != g_invert ? HIGH : LOW);
  // The driver runs from the charger's output: the cell voltage as soon as the motor draws more than the panel gives,
  // up to 4.5 V on a light load in full sun. Then the motor runs up to about 20 % faster than asked.
  uint32_t full = core::dutyPermille(power::vbatMv(), m.motorMv);
  core::GuardConfig limits;
  limits.floorSpeed = core::mmToCounts(tune::NO_LOAD_MM_S_PER_V * m.motorMv / 1000.0f * tune::FLOOR_PERCENT / 100.0f);
  core::MoveGuard guard;
  guard.start(from, dir, limits);
  bool released = digitalRead(pin::BUTTON) == HIGH;  // a press that started this move must end before one can stop it
  uint8_t pressedTicks = 0, lowReads = 0;
  uint32_t t0 = millis(), tick = 0;
  TickType_t wake = xTaskGetTickCount();
  Result res = Result::Running;
  while (res == Result::Running) {
    uint32_t elapsed = millis() - t0;
    drive(elapsed >= tune::RAMP_MS ? full : full * (30 + 70 * elapsed / tune::RAMP_MS) / 100);  // soft start
    vTaskDelayUntil(&wake, pdMS_TO_TICKS(TICK_MS));
    int32_t c = counts();
    core::MoveGuard::Verdict v = guard.feed(c);
    g_speed = guard.speed();
    if (digitalRead(pin::BUTTON) == HIGH) {
      released = true;
      pressedTicks = 0;
    } else if (released && ++pressedTicks >= 3) {
      g_byButton = true;
      res = Result::Stopped;
    }
    if (res != Result::Running) break;
    if (g_stop) {
      res = Result::Stopped;
    } else if (dir > 0 ? c >= m.target : c <= m.target) {
      res = Result::Reached;
    } else if (v == core::MoveGuard::Verdict::Stalled) {
      res = Result::Stalled;
    } else if (v == core::MoveGuard::Verdict::Blocked) {
      res = Result::Blocked;
    } else if (v == core::MoveGuard::Verdict::WrongWay) {
      res = Result::WrongWay;
    } else if (elapsed > m.timeoutMs) {
      res = Result::TimedOut;
    } else if (++tick % 10 == 0) {  // battery under load, every 100 ms
      lowReads = power::vbatMv() < tune::VBAT_ABORT_MV ? lowReads + 1 : 0;
      if (lowReads >= 3) res = Result::LowVoltage;
    }
  }
  drive(0);                          // both outputs low: the motor brakes
  for (int i = 0; i < 20; i++) {     // comes to rest; the encoder still counts, and the button still counts as "stop"
    vTaskDelay(pdMS_TO_TICKS(TICK_MS));
    if (digitalRead(pin::BUTTON) == HIGH) {
      released = true;
      pressedTicks = 0;
    } else if (released && res != Result::Stopped && ++pressedTicks >= 3) {
      g_stop = true;
    }
  }
  digitalWrite(pin::DRV_VCC, LOW);
  g_speed = 0;
  return res;
}

void task(void*) {
  for (;;) {
    ulTaskNotifyTake(pdTRUE, portMAX_DELAY);
    g_result = runMove(g_move);
    g_busy = false;
  }
}

}  // namespace

void begin(int32_t startCounts, bool invert, bool encFlip) {
  holdLow(pin::DRV_VCC, false);  // take over from the hold that kept them low during the sleep
  holdLow(pin::MOT_ENABLE, false);
  holdLow(pin::ENC_VCC, false);
  pinMode(pin::MOT_PHASE, OUTPUT);
  digitalWrite(pin::MOT_PHASE, LOW);
  ledcAttach(pin::MOT_ENABLE, PWM_HZ, PWM_BITS);
  drive(0);
  pinMode(pin::ENC_VCC, OUTPUT);
  digitalWrite(pin::ENC_VCC, HIGH);  // encoder on while awake, so a push by hand is counted too
  delay(2);
  encoderBegin();
  setDirection(invert, encFlip);
  setCounts(startCounts);
  xTaskCreate(task, "motor", 4096, nullptr, 5, &g_task);
}

void setDirection(bool invert, bool encFlip) {
  int32_t now = g_unit ? counts() : 0;
  g_invert = invert;
  g_sign = invert != encFlip ? -1 : 1;
  if (g_unit) setCounts(now);
}

int32_t counts() { return g_offset + g_sign * hardware(); }

void setCounts(int32_t c) { g_offset = c - g_sign * hardware(); }

bool start(const Move& m) {
  if (g_busy) return false;
  g_move = m;
  g_byButton = false;
  g_result = Result::Running;
  g_busy = true;
  xTaskNotifyGive(g_task);
  return true;
}

void stop() { g_stop = true; }
void clearStop() { g_stop = false; }
bool stopRequested() { return g_stop; }
bool busy() { return g_busy; }
Result result() { return g_result; }
bool stoppedByButton() { return g_byButton; }
int32_t speed() { return g_speed; }

const char* name(Result r) {
  switch (r) {
    case Result::None: return "none";
    case Result::Running: return "running";
    case Result::Reached: return "reached";
    case Result::Stopped: return "stopped";
    case Result::Blocked: return "blocked";
    case Result::Stalled: return "stalled";
    case Result::WrongWay: return "wrong way";
    case Result::TimedOut: return "timed out";
    case Result::LowVoltage: return "low voltage";
  }
  return "?";
}

void off() {
  drive(0);
  ledcDetach(pin::MOT_ENABLE);
  holdLow(pin::MOT_ENABLE, true);  // a sleeping chip lets go of its pins: hold them, so the driver cannot wake by itself
  holdLow(pin::DRV_VCC, true);
  holdLow(pin::ENC_VCC, true);
}

}  // namespace motor
