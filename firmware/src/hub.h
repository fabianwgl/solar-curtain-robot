// Wi-Fi and the sealed link to the hub (docs/hub-protocol.md).
#pragma once
#include <Arduino.h>

namespace hub {

bool wifiUp(uint32_t timeoutMs);
void wifiDown();
bool wifiIsUp();
int rssi();

// Sends one sealed message and opens the sealed reply.
// Returns the reply's length (>= 0), -<HTTP status>, or -1 on a network or seal error.
int exchange(const char* kind, const uint8_t* plain, size_t len, uint8_t* reply, size_t replyMax);

void setClock(uint64_t unixMs);
bool ntp(uint32_t timeoutMs);  // for a robot with Wi-Fi but no hub: the schedule still needs the time
bool clockValid();
void forgetKey();  // after the hub settings changed

}  // namespace hub
