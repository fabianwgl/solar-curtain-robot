#include "console.h"

namespace console {
namespace {
char g_line[200];
size_t g_len = 0;
}  // namespace

bool plugged() { return HWCDC::isPlugged(); }

bool poll(void (*handle)(int argc, char** argv)) {
  bool handled = false;
  while (Serial.available()) {
    char c = (char)Serial.read();
    if (c == '\r' || c == '\n') {
      if (!g_len) continue;
      g_line[g_len] = 0;
      g_len = 0;
      char* argv[MAX_ARGS];
      int argc = 0;
      for (char* tok = strtok(g_line, " \t"); tok && argc < MAX_ARGS; tok = strtok(nullptr, " \t")) argv[argc++] = tok;
      if (argc) {
        handle(argc, argv);
        handled = true;
      }
    } else if (g_len < sizeof g_line - 1) {
      g_line[g_len++] = c;
    }
  }
  return handled;
}

bool stopTyped() {
  bool stop = false;
  while (Serial.available()) {
    char c = (char)Serial.read();
    if (c == 's' || c == 'S' || c == ' ') stop = true;
  }
  return stop;
}

}  // namespace console
