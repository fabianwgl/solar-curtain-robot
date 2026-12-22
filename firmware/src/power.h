// Supply and panel voltage, and the switch between panel and supply.
//
// The charger sits in the battery box and looks after the cell by itself (temperature, 4.2 V, 3.0 V). The robot only sees
// its supply: the panel's 4-5 V in the sun, else the cell's voltage, which comes back through the USB-C cable.
#pragma once
#include <Arduino.h>

namespace power {

void begin();
void panel(bool on);  // off: the robot runs from the cell and nothing charges. Settle time: SETTLE_MS
uint16_t supplyMv();  // what the robot runs on now; safe to call from the motor task
uint16_t cellMv();    // cell voltage: switches the panel off for a moment if there is light
uint16_t panelMv();
float chipC();        // the chip's own sensor: close to the air in the case right after waking

constexpr uint32_t SETTLE_MS = 80;  // supply capacitors and the 10 nF at the sense pin

}  // namespace power
