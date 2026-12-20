// Line console on the USB port, for setup and bench tests.
#pragma once
#include <Arduino.h>

namespace console {

constexpr int MAX_ARGS = 8;

// Reads what has arrived; calls `handle` once per complete line. True if a line was handled.
bool poll(void (*handle)(int argc, char** argv));
// During a move: true once "s" or a space has been typed.
bool stopTyped();
bool plugged();  // a computer is on the USB port

}  // namespace console

// Prints only when a computer listens: on battery the USB port would only slow things down.
#define LOG(...)                                   \
  do {                                             \
    if (console::plugged()) Serial.printf(__VA_ARGS__); \
  } while (0)
