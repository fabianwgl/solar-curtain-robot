// Battery and panel voltage, temperature, and the switch that stops charging.
#pragma once
#include <Arduino.h>

namespace power {

void begin();
uint16_t vbatMv();          // cell voltage; safe to call from the motor task
uint16_t panelMv();
float chipC();              // the chip's own sensor: close to the air in the case right after waking
float cellC();              // NTC on the cell; NAN while the panel does not power the charger
bool charging();            // charger STAT2 low
void blockCharge(bool on);  // on: /CE held high, also through deep sleep

}  // namespace power
