# Parts list (one robot)

Maker links and maker prices, read in December 2026; they change. Parts without a link are standard parts that any
electronics or hardware shop has. Quantities are for one robot: double them for a pair.

Read "Known issues" in the README before ordering: the springs will change.

## Electronics

| Ref | Part | Qty | Maker | Price | Why this one (source) |
|---|---|---|---|---|---|
| U1 | Seeed XIAO ESP32C6 | 1 | [Seeed](https://www.seeedstudio.com/Seeed-Studio-XIAO-ESP32C6-p-5884.html) | 5.20 USD | 15 uA deep sleep on the battery pads ([wiki](https://wiki.seeedstudio.com/xiao_esp32c6_getting_started)) |
| M1 | Pololu 298:1 Micro Metal Gearmotor HPCB 6V, 12 CPR encoder, **side** connector | 1 | [Pololu #5199](https://www.pololu.com/product/5199) | 32.45 USD (price of the twin #5198) | 3.4 kg cm stall at 6 V, encoder works from 2.7 V |
| - | 6-pin JST SH cable, 12 cm | 1 | [Pololu #4762](https://www.pololu.com/product/4762) | 2.10 USD | Fits the encoder connector |
| U3 | Pololu DRV8838 carrier | 1 | [Pololu #2990](https://www.pololu.com/product/2990) | 5.95 USD | 0-11 V motor supply, 1.7 A |
| U2 | Adafruit bq25185 solar charger | 1 | [Adafruit #6091](https://www.adafruit.com/product/6091) | 6.95 USD | In the battery box. Its USB-C socket is the socket of the box. NTC input ([guide](https://learn.adafruit.com/adafruit-bq25185-usb-dc-solar-lithium-ion-polymer-charger)) |
| BT1 | 18650 cell **with protection** | 1 | see "Battery" | | |
| PV1 | Solar panel 6 V 1 W, 110 x 60 x 3 mm | 1 | sold by many shops | | 166 mA at 6 V. The tray is made for this size |
| U4, U6 | One-way switch MAX40200AUK+T | 2 | [Analog Devices](https://www.analog.com/en/products/max40200.html) | about 1-2 USD | One in the box, one in the robot. Blocks from the first microamps on and loses only about 0.1 V at 0.5 A. A Schottky diode loses 0.3 V: too much for the controller when the motor is stalled |
| - | Adapter board SOT-23 to 0.1 inch | 2 | [SparkFun BOB-00717](https://www.sparkfun.com/sparkfun-sot23-to-dip-adapter.html) | 1.25 USD | For U4 and U6, which are 3 mm small |
| U5 | 5 V regulator MCP1702-5002E/TO | 1 | [Microchip](https://www.microchip.com/en-us/product/MCP1702) | | In the robot. The bare panel gives up to about 7 V, too much for a USB-C cable and for the controller |
| J1 | USB-C socket on a board, with 5.1 k resistors | 1 | [Adafruit #4090](https://www.adafruit.com/product/4090) | 2.95 USD | The socket of the robot |
| W1 | USB-C to USB-C cable marked 5 A or 100 W | 1 | see "USB-C cable" | | |
| RT1 | NTC **6.8 k**, B 3977, with leads | 1 | [Vishay NTCLE100E3682HB0](https://www.vishay.com/en/product/29049/) | | Taped to the cell. **Not the usual 10 k:** with 6.8 k the charger stops at about 45 C, with 10 k only at 60 C |
| F1 | Fuse 3 A, axial, 2.8 x 7.1 mm | 1 | [Littelfuse 0251003](https://www.littelfuse.com/products/fuses/axial-radial-thru-hole-fuses/pico-fuses/251/251003.aspx) | | In the plus lead next to the cell. For a short circuit in the box: opens within 0.3 s at 8.25 A |
| SW1 | Push button 6 x 6 mm, 4.3 mm high | 1 | any | | |
| C3 | 47 uF, 16 V or more, low ESR, up to 5 x 11 mm | 1 | any | | At the motor driver, plus side to VLINK. Not bigger: U4 and U6 allow 100 uF behind them, and the boards already have about 33 uF there |
| C1 | 10 nF ceramic | 1 | any | | Small, so that the battery reading settles within 80 ms |
| C2, C4 | 100 nF ceramic | 2 | any | | |
| C5, C6, C7 | 1 uF ceramic, 16 V or more | 3 | any | | At U5, U6 and U4 |
| R1, R2, R3 | 2.2 Mohm | 3 | any | | 5 % parts: set the reading once with the `vbat` command |
| R4 | 1 Mohm | 1 | any | | |
| R5, R6 | 470 kohm | 2 | any | | Keep the panel switched on when the controller does nothing |
| - | JST-PH 2-pin lead, female | 2 | any | | Battery and load plugs of the charger, both inside the box |
| - | Perfboard, about 25 x 20 mm | 1 | any | | For U5, U6 and the small parts next to them |

Small panels are often sold with impossible ratings. Full sun is about 1000 W per m2 and such cells turn roughly a fifth of it into power,
so a panel of 40 cm2 cannot give 2 W.

### Battery

Best: a ready pack with protection circuit and leads, up to 69.5 x 18.5 mm.

- [Adafruit #1781](https://www.adafruit.com/product/1781), 2200 mAh, JST-PH: the right part, but it was out of stock in December 2026.
- Similar packs exist with a JST **VH 3.96 mm** plug: then the plug has to be changed.

Second choice: a bare protected cell up to 69.5 x 18.5 mm, for example XTAR 18650 2600 mAh (69.2 x 18.4 mm). These have no leads.

**Safety:**

- Never solder directly onto a cell: the heat damages it. Use a pack with leads, or have a shop spot-weld tabs.
- Cut the pack's two leads one at a time. Cutters across both of them short the cell.
- Plug polarity is not standard between sellers. Check plus and minus with a meter against the marks on the charger
  board before the first plug-in.
- Never lead the cell to a USB-C plug or socket without U4. Without it the 5 V from the robot goes past the charger into the cell.

### USB-C cable

Any USB-C to USB-C cable that is **marked 5 A or 100 W**, for example [Delock 80763](https://www.delock.com/produkt/80763/merkmale.html) (1 m; about 3.8 mm thick
according to a shop's data, not measured). A cable for 3 A may lose 80 mV more in a stall, and then the controller can restart.

- **Length:** 0.5 m for a rod 2.25 m or more above the floor, 1 m for a rod 2.75 m or more above it, never longer (`docs/calculations.md`, 7).
- Rail and clips are made for a cable 3.8 mm thick. Measure yours, and make them to match if it differs: `uv run cad/curtain_robot.py --cable 4.5`
- The openings take the largest plug body that USB-C allows, 12.35 x 6.5 mm. Thick "armoured" plugs do not fit.

What you can plug in where:

| | Robot | Battery box |
|---|---|---|
| The other end of the cable | normal use | normal use |
| Phone charger, USB-A socket with an A-to-C cable | runs the robot | charges the cell |
| Phone charger, USB-C socket | runs the robot | may refuse: it starts only when it finds no voltage on the cable, and the box puts the cell's voltage there |

## Mechanical

| Part | Qty |
|---|---|
| Ball bearing 623ZZ, 3 x 10 x 4 mm | **5** (4 idlers, 1 roller) |
| O-ring 16 x 3 mm, NBR 70 | 2 + spares |
| Compression spring, see below | 2 |
| M3 x 20 pan head (yoke pins) | 4 |
| M3 x 16 (spring preload) | 2 |
| M3 x 12 pan head (6 cover, 2 panel, 1 roller axle, 2 battery box) | 11 |
| M3 x 70, or M3 threaded rod cut to 70 mm (idler axles) | 2 |
| M3 nut | 6 (2 preload, 4 idler axles) |
| Shim washer 3 x 5 x 0.5 mm (roller axle, under the screw head) | 1 |
| M2.5 x 6 (USB-C board) | 2 |
| Zip tie, up to 3 mm wide (motor) | 1 |

Countersunk heads do not seat in these holes: use pan or socket heads.

Idler axle, from the outside in, on each side: nut, yoke leg, its printed cone, bearing. The cone touches only the bearing's
inner ring. Do not put a normal M3 washer or nut against a bearing: they are wider than the inner ring and rub on the shield.

### Springs

Needed: outside 8-9 mm, inside more than 5 mm, free length 25-30 mm, about 2-4 N/mm. No shop page found states a spring
that meets all of it, so this is the least certain part.

Check a spring on a kitchen scale: somewhere between 17.6 and 11.5 mm long (the range the preload screws reach) it must push
with 2.3-3.3 kg, without its coils touching. That gives the 20-28 N at the roller from `docs/calculations.md`.

## Changes to the charger board

1. Remove both LEDs, the green one (PWR) and the orange one (CHG). Both hang on the load rail: the green one costs about 38 mAh a day, the orange one
   15-20 mAh a day while charging (calculated from the board schematic).
2. Cut the TH jumper. The two NTC wires go to TH and to a GND pad of this board.
3. Lead a wire from the output of U4 to the pad of diode D2 that faces the USB-C socket, the end **without** the stripe. That is the plus of the socket (VBUS).
   Not to the end with the stripe: from there the diode blocks the way to the socket, and the robot gets nothing at night.

## Printed parts

13 pieces and 8 clips, all in `cad/out/`: body, cover, arm, roller, panel_frame, battery_box and battery_cap once, idler_spool and spring_cup twice,
two yokes of the size for your rod (`cad/fit_check.md`), cable_clip eight times.

PETG or ABS/ASA. The battery box is better in a flame-retardant filament, for example [Prusament PETG V0](https://www.prusa3d.com/product/prusament-petg-v0/) (UL 94 V-0).
