#include "hub.h"

#include <WiFi.h>
#include <errno.h>
#include <fcntl.h>
#include <strings.h>
#include <sys/time.h>
#include <time.h>

#include "esp_sntp.h"
#include "lwip/sockets.h"
#include "mbedtls/gcm.h"
#include "store.h"

namespace hub {
namespace {

constexpr size_t NONCE_LEN = 12, TAG_LEN = 16, MAX_PLAIN = 640, MAX_REPLY = 96;
constexpr uint32_t CONNECT_TIMEOUT_MS = 5000, IO_TIMEOUT_S = 6;
constexpr time_t CLOCK_VALID_AFTER = 1700000000;

int g_sock = -1;
mbedtls_gcm_context g_gcm;
bool g_gcmReady = false;

void closeSocket() {
  if (g_sock >= 0) close(g_sock);
  g_sock = -1;
}

bool connectSocket() {
  if (g_sock >= 0) return true;
  IPAddress ip;
  if (!ip.fromString(store::cfg.host) && !WiFi.hostByName(store::cfg.host.c_str(), ip)) return false;
  int s = socket(AF_INET, SOCK_STREAM, IPPROTO_TCP);
  if (s < 0) return false;
  sockaddr_in to = {};
  to.sin_family = AF_INET;
  to.sin_port = htons(store::cfg.port);
  to.sin_addr.s_addr = (uint32_t)ip;
  int flags = fcntl(s, F_GETFL, 0);
  fcntl(s, F_SETFL, flags | O_NONBLOCK);
  int r = connect(s, (sockaddr*)&to, sizeof to);
  if (r < 0 && errno != EINPROGRESS) {
    close(s);
    return false;
  }
  if (r < 0) {
    fd_set w;
    FD_ZERO(&w);
    FD_SET(s, &w);
    timeval tv = {(time_t)(CONNECT_TIMEOUT_MS / 1000), 0};
    int err = 0;
    socklen_t len = sizeof err;
    if (select(s + 1, nullptr, &w, nullptr, &tv) <= 0 || getsockopt(s, SOL_SOCKET, SO_ERROR, &err, &len) < 0 || err) {
      close(s);
      return false;
    }
  }
  fcntl(s, F_SETFL, flags & ~O_NONBLOCK);
  timeval io = {(time_t)IO_TIMEOUT_S, 0};
  setsockopt(s, SOL_SOCKET, SO_SNDTIMEO, &io, sizeof io);
  setsockopt(s, SOL_SOCKET, SO_RCVTIMEO, &io, sizeof io);
  int on = 1;
  setsockopt(s, IPPROTO_TCP, TCP_NODELAY, &on, sizeof on);
  g_sock = s;
  return true;
}

bool sendAll(const uint8_t* p, size_t n) {
  while (n) {
    int r = send(g_sock, p, n, 0);
    if (r < 0 && errno == EINTR) continue;
    if (r <= 0) return false;
    p += r;
    n -= r;
  }
  return true;
}

// nonce = direction[1] | cold-start counter[4] | message counter[7]: never repeats for one key
void makeNonce(uint8_t* n, uint8_t direction, uint64_t seq) {
  n[0] = direction;
  for (int i = 0; i < 4; i++) n[1 + i] = (uint8_t)(store::rtc.boot >> (24 - 8 * i));
  for (int i = 0; i < 7; i++) n[5 + i] = (uint8_t)(seq >> (48 - 8 * i));
}

bool sealReady() {
  if (g_gcmReady) return true;
  mbedtls_gcm_init(&g_gcm);
  if (mbedtls_gcm_setkey(&g_gcm, MBEDTLS_CIPHER_ID_AES, store::cfg.key, 256) != 0) return false;
  g_gcmReady = true;
  return true;
}

int exchangeOnce(const char* kind, const uint8_t* plain, size_t len, uint8_t* reply, size_t replyMax) {
  const char* device = store::cfg.device.c_str();
  static uint8_t out[NONCE_LEN + MAX_PLAIN + TAG_LEN];
  size_t total = NONCE_LEN + len + TAG_LEN;
  uint64_t seq = ++store::rtc.seq;
  makeNonce(out, 0, seq);
  char aad[96];
  int aadLen = snprintf(aad, sizeof aad, "hub1|%s|%s", device, kind);
  const uint8_t* input = len ? plain : out + NONCE_LEN;  // the cipher refuses a null pointer even for 0 bytes
  if (mbedtls_gcm_crypt_and_tag(&g_gcm, MBEDTLS_GCM_ENCRYPT, len, out, NONCE_LEN, (const uint8_t*)aad, aadLen, input,
                                out + NONCE_LEN, TAG_LEN, out + NONCE_LEN + len) != 0) {
    return -1;
  }
  char head[260];
  int headLen = snprintf(head, sizeof head,
                         "POST /v1/%s HTTP/1.1\r\nHost: %s\r\nX-Device: %s\r\n"
                         "Content-Type: application/octet-stream\r\nContent-Length: %u\r\n\r\n",
                         kind, store::cfg.host.c_str(), device, (unsigned)total);
  if (headLen <= 0 || headLen >= (int)sizeof head) return -1;
  if (!sendAll((const uint8_t*)head, headLen) || !sendAll(out, total)) return -1;

  // the reply: headers, then nonce + sealed bytes + tag
  char in[512];
  size_t have = 0;
  char* bodyAt = nullptr;
  while (!bodyAt) {
    if (have >= sizeof in - 1) return -1;
    int r = recv(g_sock, in + have, sizeof in - 1 - have, 0);
    if (r < 0 && errno == EINTR) continue;
    if (r <= 0) return -1;
    have += r;
    in[have] = 0;
    char* end = strstr(in, "\r\n\r\n");
    if (end) bodyAt = end + 4;
  }
  int status = 0;
  if (sscanf(in, "HTTP/1.%*d %d", &status) != 1) return -1;
  if (status != 200) return -status;
  char* cl = strcasestr(in, "content-length:");
  if (!cl) return -1;
  size_t bodyLen = (size_t)atoi(cl + 15);
  if (bodyLen < NONCE_LEN + TAG_LEN || bodyLen > NONCE_LEN + MAX_REPLY + TAG_LEN) return -1;
  size_t want = bodyLen - NONCE_LEN - TAG_LEN;
  if (want > replyMax) return -1;
  uint8_t body[NONCE_LEN + MAX_REPLY + TAG_LEN];
  size_t got = have - (bodyAt - in);
  if (got > bodyLen) return -1;
  memcpy(body, bodyAt, got);
  while (got < bodyLen) {
    int r = recv(g_sock, body + got, bodyLen - got, 0);
    if (r < 0 && errno == EINTR) continue;
    if (r <= 0) return -1;
    got += r;
  }
  uint8_t expect[NONCE_LEN];
  makeNonce(expect, 1, seq);  // the reply must answer this very message
  if (memcmp(body, expect, NONCE_LEN) != 0) return -1;
  aadLen = snprintf(aad, sizeof aad, "hub1r|%s|%s", device, kind);
  uint8_t scratch[1];
  if (mbedtls_gcm_auth_decrypt(&g_gcm, want, body, NONCE_LEN, (const uint8_t*)aad, aadLen, body + NONCE_LEN + want, TAG_LEN,
                               body + NONCE_LEN, want ? reply : scratch) != 0) {
    return -1;
  }
  return (int)want;
}

}  // namespace

bool wifiIsUp() { return WiFi.status() == WL_CONNECTED; }
int rssi() { return wifiIsUp() ? WiFi.RSSI() : 0; }

bool wifiUp(uint32_t timeoutMs) {
  if (wifiIsUp()) return true;
  store::Settings& c = store::cfg;
  store::Rtc& r = store::rtc;
  if (!c.ssid.length()) return false;
  WiFi.persistent(false);
  WiFi.mode(WIFI_STA);
  WiFi.setAutoReconnect(false);
  if (r.channel) {  // same access point as last time: no scan
    WiFi.begin(c.ssid.c_str(), c.pass.c_str(), r.channel, r.bssid);
  } else {
    WiFi.begin(c.ssid.c_str(), c.pass.c_str());
  }
  uint32_t t0 = millis();
  while (!wifiIsUp() && millis() - t0 < timeoutMs) delay(20);
  if (!wifiIsUp()) {
    r.channel = 0;  // next time: scan
    wifiDown();
    return false;
  }
  r.channel = (uint8_t)WiFi.channel();
  const uint8_t* bssid = WiFi.BSSID();
  if (bssid) memcpy(r.bssid, bssid, 6);
  return true;
}

void wifiDown() {
  closeSocket();
  WiFi.disconnect(true, false);
  WiFi.mode(WIFI_OFF);
}

int exchange(const char* kind, const uint8_t* plain, size_t len, uint8_t* reply, size_t replyMax) {
  if (!store::cfg.paired || len > MAX_PLAIN || !sealReady()) return -1;
  for (int attempt = 0; attempt < 3; attempt++) {
    bool reused = g_sock >= 0;
    if (!connectSocket()) return -1;
    int r = exchangeOnce(kind, plain, len, reply, replyMax);
    if (r >= 0) return r;
    closeSocket();
    if (r == -1 && reused) continue;  // the hub had closed the idle connection: a fresh one, a fresh message
    if (r == -409) {  // the hub has seen a later message from this id: jump well ahead and try once more
      store::bumpBoot(1024);
      continue;
    }
    return r;
  }
  return -1;
}

bool clockValid() { return time(nullptr) > CLOCK_VALID_AFTER; }

void setClock(uint64_t unixMs) {
  timeval tv = {(time_t)(unixMs / 1000), (suseconds_t)(unixMs % 1000 * 1000)};
  settimeofday(&tv, nullptr);
}

bool ntp(uint32_t timeoutMs) {
  sntp_set_sync_status(SNTP_SYNC_STATUS_RESET);  // wait for a fresh answer, not for the clock we already have
  configTzTime(store::cfg.tz.c_str(), "pool.ntp.org", "time.cloudflare.com");
  uint32_t t0 = millis();
  bool fresh = false;
  while (!(fresh = sntp_get_sync_status() == SNTP_SYNC_STATUS_COMPLETED) && millis() - t0 < timeoutMs) delay(50);
  esp_sntp_stop();
  return fresh && clockValid();
}

void forgetKey() {
  if (g_gcmReady) mbedtls_gcm_free(&g_gcm);
  g_gcmReady = false;
  closeSocket();
}

}  // namespace hub
