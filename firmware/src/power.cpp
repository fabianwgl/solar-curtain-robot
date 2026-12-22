#include "power.h"

#include "config.h"
#include "pins.h"
#include "store.h"

namespace power {
namespace {

SemaphoreHandle_t g_lock;

uint32_t readMv(uint8_t pin, int samples) {
  xSemaphoreTake(g_lock, portMAX_DELAY);
  uint32_t sum = 0;
  for (int i = 0; i < samples; i++) sum += analogReadMilliVolts(pin);
  xSemaphoreGive(g_lock);
  return sum / samples;
}

}  // namespace

void begin() {
  g_lock = xSemaphoreCreateMutex();
  panel(true);
  analogReadMilliVolts(pin::VLINK_SENSE);  // the first reading after start is off
  analogReadMilliVolts(pin::VPANEL_SENSE);
}

void panel(bool on) {
  // Only ever pulled low or left open. Open is what a reset, a crash and deep sleep do too: the panel is then on.
  if (on) {
    pinMode(pin::SUN_EN, INPUT);
  } else {
    digitalWrite(pin::SUN_EN, LOW);
    pinMode(pin::SUN_EN, OUTPUT);
  }
}

uint16_t supplyMv() {  // divider 2.2 M / 2.2 M
  return (uint16_t)(readMv(pin::VLINK_SENSE, 4) * 2 * store::cfg.vbatCal / 1000);
}

uint16_t cellMv() {
  bool lit = panelMv() >= tune::PANEL_FEEDS_MV;
  if (lit) {
    panel(false);
    delay(SETTLE_MS);
  }
  uint16_t mv = supplyMv() + tune::LINK_LOSS_MV;
  if (lit) panel(true);
  return mv;
}

uint16_t panelMv() {  // divider 2.2 M / 1 M
  return (uint16_t)(readMv(pin::VPANEL_SENSE, 4) * 32 / 10);
}

float chipC() { return temperatureRead(); }

}  // namespace power
