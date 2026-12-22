// Numbers to tune on the real robot. Values marked [estimate] have not been measured yet.
#pragma once
#include <stdint.h>

#define FW_VERSION "curtain-0.2.0"

namespace tune {
constexpr uint16_t CRUISE_MV = 3600;       // motor voltage for normal travel (PWM tracks the battery) [estimate]
constexpr uint16_t CREEP_MV = 2400;        // gentle approach to the open end [estimate]
constexpr uint16_t SUPPLY_ABORT_MV = 3050; // supply sags below this while the motor runs: stop. The controller needs 3.0 V
constexpr uint16_t LINK_LOSS_MV = 40;      // lost between the cell and the robot at the 30 mA of the awake chip (docs/calculations.md, 7) [estimate]
constexpr uint16_t PANEL_FEEDS_MV = 2500;  // below this the panel cannot lift the supply above the cell
constexpr uint32_t RAMP_MS = 250;          // soft start
constexpr uint32_t MAX_MOVE_MS = 150000;   // no single move may last longer
constexpr float MIN_SPEED_MM_S = 12.0f;    // slowest speed still accepted when sizing a move's time limit [estimate]
constexpr float MAX_TRAVEL_MM = 3000.0f;   // longest rod a calibration run will travel
constexpr float MIN_TRAVEL_MM = 100.0f;    // shorter than this: the calibration is refused
constexpr float HOME_ZONE_MM = 15.0f;      // the last stretch before the open end is done at creep speed
constexpr float BACK_OFF_MM = 3.0f;        // step back after pressing against an end
constexpr float RUN_UP_MM = 40.0f;         // calibration first steps away from the end, so the run back has a normal speed to compare with
constexpr float FAR_OFF_MM = 100.0f;       // an end felt further than this from where it should be is reported as "blocked"
constexpr float NO_LOAD_MM_S_PER_V = 21.7f;  // 110 rpm at 6 V (datasheet) x 71 mm per turn
constexpr uint8_t FLOOR_PERCENT = 30;      // slower than this share of the no-load speed = blocked [estimate]

constexpr uint32_t HOUSEKEEP_S = 300;      // wake at least this often to check battery and light
constexpr uint32_t CELL_READ_S = 3600;     // in the light the cell is read this often: each time the panel is off for a moment, which
                                           // also restarts the charger's 6 h timer. Not more often: its 90 min timer for a bad cell must be able to run out
constexpr uint32_t CELL_FRESH_S = 60;      // a move reads the cell again when the last reading is older than this
constexpr uint32_t CLOCK_ONLY_S = 21600;   // Wi-Fi but no hub: fetch the time this often
constexpr uint32_t LOW_POLL_S = 900;       // battery low: talk to the hub no more often than this
constexpr uint32_t CRITICAL_POLL_S = 21600;
constexpr uint32_t SCHEDULE_CATCHUP_S = 600;  // a scheduled move missed by more than this is skipped
constexpr uint32_t WIFI_TIMEOUT_MS = 8000;
constexpr uint32_t SETUP_AWAKE_MS = 60000;    // after power-on the console stays up this long
constexpr uint32_t BUTTON_AWAKE_MS = 8000;    // after a button action, wait this long for another press
}  // namespace tune
