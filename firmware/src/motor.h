// Motor driver, encoder, and the task that runs one move and stops it when something is wrong.
#pragma once
#include <Arduino.h>

namespace motor {

enum class Result : uint8_t { None, Running, Reached, Stopped, Blocked, Stalled, WrongWay, TimedOut, LowVoltage };

struct Move {
  int32_t target;      // encoder counts (0 = open end, more = towards closed)
  uint16_t motorMv;    // voltage for the motor; the PWM duty follows the battery
  uint32_t timeoutMs;
};

void begin(int32_t counts, bool invert, bool encFlip);
void setDirection(bool invert, bool encFlip);
int32_t counts();
void setCounts(int32_t counts);
bool start(const Move& m);   // false if a move is running
void stop();                 // from any task; stays in force for all following moves until clearStop()
void clearStop();            // at the start of a new job (a job can be several moves)
bool stopRequested();
bool busy();
Result result();             // of the last move
bool stoppedByButton();      // the last move ended because the button was pressed
int32_t speed();             // counts per second, last value of the running move
const char* name(Result r);
void off();                  // before deep sleep

}  // namespace motor
