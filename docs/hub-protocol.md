# Hub protocol (robot side)

What the firmware speaks. The hub side does not exist yet: this is the contract for it.

## Transport

- Plain HTTP: `POST /v1/curtain`, header `X-Device: <device id>`, body `application/octet-stream`.
- Device id starts with `curtain-`. Each robot has its own 32-byte key (AES-256-GCM).
- Request body = `nonce[12] || ciphertext || tag[16]`.
  - `nonce = direction[1] || boot[4] || seq[7]`, big endian. `direction` is 0 for the robot, 1 for the hub.
  - `boot` goes up at every cold start (kept in flash), `seq` with every message: a nonce is never reused.
  - Extra authenticated text: `hub1|<device id>|curtain`.
- Reply (HTTP 200) body has the same shape. Its nonce must be the request's nonce with `direction = 1`;
  extra authenticated text: `hub1r|<device id>|curtain`.
- HTTP 409 = the hub has already seen a later message from this id: the robot adds 1024 to `boot` and retries once.
- HTTP 401/403 = unknown device or bad seal.

## Request: status (JSON)

```json
{"fw":"curtain-0.2.0","state":"idle","pos":100,"cal":1,"travel_mm":1042,"mv":3987,"supply_mv":4620,"panel_mv":5210,
 "sun":1,"temp_c":24.5,"battery":"ok",
 "last":{"by":"schedule","result":"reached","at":1797768000},"cmd":41,
 "button":{"n":3,"pos":0,"at":1797760000},"poll_s":300,"sched_v":7,"rssi":-61,
 "wake":"timer","fails":0,"brownouts":0}
```

- `state`: `idle` or `moving`. `pos`: percent open (100 = open, 0 = closed), -1 = not calibrated.
- `battery`: `ok`, `low`, `critical`. `last.result`: `reached`, `stopped`, `blocked`, `stalled`, `wrong way`, `timed out`, `low voltage`, `none`.
- `mv`: the battery cell, up to one hour old in the light. `supply_mv`: what the robot runs on now, from the panel or from the cell.
- `sun`: 1 = the panel carries the robot. Whether the cell is charging is not reported: the charger sits in the battery box and has no data wire.
- `temp_c`: the chip.
- `cmd`: id of the last hub command the robot took. The hub stops sending a command once it sees its id here.
- `button`: `n` goes up with every button action (kept in flash); `pos` is where that press sent the curtain.
  **Pair sync:** when `n` goes **up**, the hub queues `goto pos` for the other robot of the pair. If `n` goes down (settings erased), only store the new value.
- `sched_v`: schedule version the robot holds.

## Reply (binary, big endian)

| Bytes | Field | Meaning |
|---|---|---|
| 0 | flags | spare |
| 1-8 | clock | hub time, milliseconds since 1970. The robot sets its clock from it. |
| 9 | command | 0 none, 1 open, 2 close, 3 stop, 4 goto, 5 calibrate |
| 10 | argument | goto: percent open, 0-100 |
| 11-14 | command id | must change for every new command |
| 15-18 | run at | unix seconds; 0 = now. Up to 120 s ahead is honoured. |
| 19-20 | poll | new seconds between contacts (30 or more); 0 = keep |
| 21 | schedule version | 0 = no schedule in this reply |
| 22 | entry count n | 0-8 |
| 23... | n x 4 bytes | days mask (bit 0 = Monday ... bit 6 = Sunday), minute of day (2 bytes, local time), percent open |

Length must be exactly `23 + 4 n`. The robot stores the schedule when the version differs from its own.

## Timing

- Robots wake on wall-clock slots: every `poll` seconds, at multiples of `poll` since 1970, plus 1 s.
  Two robots with the same `poll` therefore talk to the hub in the same seconds.
- **Pair sync for hub commands:** give both robots the same `run at`, about 15-20 s after the first one fetched it.
  Each robot waits (radio on) until that second, then moves.
- While a hub-started move runs, the robot reports `state: moving` every 1.5 s. Answer with `stop` to stop it.
  Moves started by the button or the schedule run with the radio off: only the button stops those.
- Battery low: the robot contacts the hub every 15 min at most. Critical: every 6 h, and it refuses to move.
