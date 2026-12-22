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
| U2 | Adafruit bq25185 solar charger | 1 | [Adafruit #6091](https://www.adafruit.com/product/6091) | 6.95 USD | Takes the panel directly, feeds the load while charging, NTC input ([guide](https://learn.adafruit.com/adafruit-bq25185-usb-dc-solar-lithium-ion-polymer-charger)) |
| BT1 | 18650 cell **with protection** | 1 | see "Battery" | | |
| PV1 | Solar panel 6 V 1 W, 110 x 60 x 3 mm | 1 | sold by many shops | | 166 mA at 6 V. The tray is made for this size |
| RT1 | NTC 10 k, B 3435, with leads | 1 | any | | The curve the charger chip expects. Taped to the cell |
| F1 | Fuse 3 A, axial, 2.8 x 7.1 mm | 1 | [Littelfuse 0251003](https://www.littelfuse.com/products/fuses/axial-radial-thru-hole-fuses/pico-fuses/251/251003.aspx) | | In the plus lead next to the cell. It protects the cable: opens within 0.3 s at 8.25 A |
| J1 | Plug XT30(2+2), female half and male half | 1 pair | Amass ([data sheet](https://datasheet.lcsc.com/datasheet/pdf/8a36c80ffc29e926cf78cd59e3e4c412.pdf)) | | Power and NTC in one plug, 15 A. Comes apart at 12-34 N |
| - | Battery cable, 4 cores | up to 1 m | see "Battery cable" | | |
| SW1 | Push button 6 x 6 mm, 4.3 mm high | 1 | any | | |
| C3 | 47 uF, 16 V or more, low ESR, up to 5 x 11 mm | 1 | any | | At the motor driver, plus side to VSYS. Not bigger: the charger allows 100 uF on its load rail, and the boards already have about 33 uF there |
| C1, C2, C4 | 100 nF ceramic | 3 | any | | |
| R1, R2, R3 | 2.2 Mohm | 3 | any | | 5 % parts: set the reading once with the `vbat` command |
| R4 | 1 Mohm | 1 | any | | |
| R5 | 10 kohm | 1 | any | | Protects the controller's pin if a pinched cable joins the NTC wire and the battery |
| - | JST-PH 2-pin lead, female | 2 | any | | Battery and load plugs of the charger |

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
  board before the first plug-in. Do the same for the lead from LOAD to the battery pads of the XIAO.
- The female half of the plug belongs on the battery box: its contacts sit deep inside, so nothing can short them.

### Battery cable

Two thick cores carry the power (20 AWG or 0.5 mm2), two thin ones the NTC. One of these:

- The easy one: a USB 2.0 cable with "28AWG/1P + 20AWG/2C" printed on it. **Cut both USB plugs off:** with a USB plug left on, someone could push the battery into a charger.
- [L-com CSUSB](https://www.l-com.com/usb-usb-revision-20-compliant-bulk-cable-gray-100-ft-spool), sold on a 100 ft spool: 2 x 20 AWG + 2 x 28 AWG, passed the VW-1 flame test.
- A control cable LiYY 4 x 0.5 mm2, about 5.6 mm thick.

Hole, rail and clips are made for a cable 5.1 mm thick. Measure yours, and make them to match if it differs: `uv run cad/curtain_robot.py --cable 5.6`

Length: at most the rod's height above the floor minus 1.8 m, and never more than 1 m (`docs/calculations.md`, 7).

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
| M2.5 x 6 (charger board) | 4 |
| Zip tie, up to 3 mm wide (1 motor, 2 battery cable) | 3 |

Countersunk heads do not seat in these holes: use pan or socket heads.

Idler axle, from the outside in, on each side: nut, yoke leg, its printed cone, bearing. The cone touches only the bearing's
inner ring. Do not put a normal M3 washer or nut against a bearing: they are wider than the inner ring and rub on the shield.

### Springs

Needed: outside 8-9 mm, inside more than 5 mm, free length 25-30 mm, about 2-4 N/mm. No shop page found states a spring
that meets all of it, so this is the least certain part.

Check a spring on a kitchen scale: somewhere between 17.6 and 11.5 mm long (the range the preload screws reach) it must push
with 2.3-3.3 kg, without its coils touching. That gives the 20-28 N at the roller from `docs/calculations.md`.

## Changes to the charger board

1. Remove the green PWR LED: it stays lit on battery and costs about 38 mAh a day (calculated from the board schematic).
2. Cut the TH jumper. The two NTC wires of the battery cable go to TH and to a GND pad of this board, not to the battery's minus wire.
   One more wire goes from TH through R5 to the XIAO's GPIO4 pad (MTMS, on the back).
3. The BATT plug takes thin leads only: solder a JST-PH lead of up to 10 cm to the two thick cores, inside the robot.

## Printed parts

13 pieces and 8 clips, all in `cad/out/`: body, cover, arm, roller, panel_frame, battery_box and battery_cap once, idler_spool and spring_cup twice,
two yokes of the size for your rod (`cad/fit_check.md`), cable_clip eight times.

PETG or ABS/ASA. The battery box is better in a flame-retardant filament, for example [Prusament PETG V0](https://www.prusa3d.com/product/prusament-petg-v0/) (UL 94 V-0).
