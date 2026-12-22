// Wiring of the XIAO ESP32C6: same table as electronics/wiring.md.
#pragma once
#include <Arduino.h>

namespace pin {
constexpr uint8_t VBAT_SENSE = D0;    // GPIO0: cell voltage / 2
constexpr uint8_t BUTTON = D1;        // GPIO1: to ground when pressed; wakes the chip from deep sleep
constexpr uint8_t VPANEL_SENSE = D2;  // GPIO2: panel voltage x 1/3.2
constexpr uint8_t MOT_PHASE = D3;     // GPIO21: direction
constexpr uint8_t MOT_ENABLE = D4;    // GPIO22: speed (PWM); low = brake
constexpr uint8_t DRV_VCC = D5;       // GPIO23: the driver's logic supply; low = driver off
constexpr uint8_t ENC_VCC = D6;       // GPIO16: the encoder's supply
constexpr uint8_t CHG_CE = D7;        // GPIO17: high = charging off (the charger board pulls it low)
constexpr uint8_t ENC_A = D8;         // GPIO19
constexpr uint8_t ENC_B = D9;         // GPIO20
constexpr uint8_t CELL_NTC = 4;       // GPIO4, pad MTMS on the back: the charger's TH node, through 10 k
constexpr uint8_t CHG_STAT = D10;     // GPIO18: charger STAT2, low while charging
constexpr uint8_t LED = LED_BUILTIN;  // GPIO15: lit when low
}  // namespace pin
