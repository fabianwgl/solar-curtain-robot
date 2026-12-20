#include "power.h"

#include "core.h"
#include "driver/gpio.h"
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
  pinMode(pin::CHG_STAT, INPUT_PULLUP);  // the charger's status LED alone does not pull the pin to a clean high
  analogReadMilliVolts(pin::VBAT_SENSE);  // the first reading after start is off
  analogReadMilliVolts(pin::VPANEL_SENSE);
  analogSetPinAttenuation(pin::CELL_NTC, ADC_6db);  // 0.18 V at 45 degC, 1.09 V at 0 degC: a finer range than the default
  analogReadMilliVolts(pin::CELL_NTC);
}

uint16_t vbatMv() {  // divider 2.2 M / 2.2 M
  return (uint16_t)(readMv(pin::VBAT_SENSE, 4) * 2 * store::cfg.vbatCal / 1000);
}

uint16_t panelMv() {  // divider 2.2 M / 1 M
  return (uint16_t)(readMv(pin::VPANEL_SENSE, 4) * 32 / 10);
}

float chipC() { return temperatureRead(); }

float cellC() { return core::ntcTempC(readMv(pin::CELL_NTC, 8)); }

bool charging() { return digitalRead(pin::CHG_STAT) == LOW; }

void blockCharge(bool on) {
  gpio_num_t ce = (gpio_num_t)pin::CHG_CE;
  if (on) {
    pinMode(pin::CHG_CE, OUTPUT);  // set the level first: a pin still held from before the sleep never dips low
    digitalWrite(pin::CHG_CE, HIGH);
    gpio_hold_dis(ce);
    gpio_hold_en(ce);  // keeps the level while the chip sleeps
  } else {
    gpio_hold_dis(ce);
    pinMode(pin::CHG_CE, INPUT);  // the charger board's own 10 k pulls it low: charging allowed
  }
}

}  // namespace power
