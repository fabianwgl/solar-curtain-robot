# Solar curtain robot

A DIY robot that rides on a curtain rod, pushes the curtain open and closed, and charges itself from a small solar
panel on the window side. One robot per curtain; two robots make a pair.

![Two robots close and open a pair of curtains](media/curtains.gif)

**Status: design v2, do not build it yet.** Nothing has been printed, wired or flashed. New in v2: the battery left the robot
and hangs in its own box on the room side of the curtain, because the robot gets too hot for it in a sunny window.
Reviews found other problems that are not fixed yet. Read "Known issues" first.

## How it works

These are recordings of the 3D simulation in `showcase/`, not of a real robot. The printed parts are the real CAD files. The curtain moves
are sped up about 6 times.

**It pushes the rings.** The robot sits between the first two rings. Closing, the front bumper pushes ring 1.
Opening, the rear bumper pushes ring 2. The solar panel faces the window.

![Close-up of one robot pushing the curtain rings along the rod](media/closeup.gif)

**The battery hangs in the shade.** A lithium cell must not be charged above 45 C. So only the robot and its panel sit in the
sun; the cell hangs on the room side, on a cable of up to 1 m. Printed clips hold box and cable on the fabric, without holes.

![Two robots seen from the room: from each one a cable runs down the curtain to a small white battery box](media/battery.png)

**All the parts.** 13 printed pieces and 8 small clips; the rest is bought (`docs/parts.md`). Small screws are not labelled and wires are not shown.

![The robot comes apart, every main part is named, and it goes back together](media/parts.gif)

**How it grips the rod.** Two V-shaped idlers carry the weight from above. Two springs press the arm with the motor and roller up
against the rod from below, so one body fits rods of 15-40 mm (short yokes up to 22 mm, long ones above). The encoder on the motor counts the turns and feels when the
curtain is blocked.

![Cut through the robot: springs press the drive roller against the rod while it rolls](media/inside.gif)

## Wiring and voltages

[![Wiring of the panel, charger, battery, controller, motor driver and motor, with voltages and currents](electronics/schematic.png)](electronics/schematic.png)

Click the picture for full size. It shows the design as it is now; some parts will change, see "Known issues". Every pin is listed in
`electronics/wiring.md`.

| Where | Voltage | Current |
|---|---|---|
| Solar panel to charger | panel rated 6 V; about 4-5 V while charging, because the charger pulls it down (estimate) | up to 167 mA in full sun |
| Battery cell | 3.0 V empty, 4.2 V full | charged with what the panel gives, the board's limit is 500 mA |
| Battery cable, 1 m, with plug and 3 A fuse | loses 0.05 V while moving, up to 0.12 V when the motor is stalled | same as the motor |
| Charger to controller and motor driver | up to 4.5 V in sun, otherwise the cell's voltage | the charger cuts the battery off at about 3.1 A |
| Controller, encoder and all signals | 3.3 V | whole robot asleep: 24 uA (datasheet values added up). Radio on: about 80 mA on average (estimate), peaks up to 354 mA |
| Motor | up to 3.6 V on average, switched at 20 kHz straight from the battery rail | about 0.4 A moving, about 1 A stalled (estimates). Driver limit 1.7 A |
| Temperature sensor on the cell | 0.38 V at 25 C, 0.18 V at 45 C | 38 uA from the charger |
| Battery measurement | half the cell voltage, 1.5-2.1 V | below 1 uA |
| Panel measurement | panel voltage / 3.2, so 1.9 V at 6 V and about 1.2-1.6 V while charging | about 2 uA |

Use a 6 V panel only. Above about 11.5 V the panel measurement goes over the 3.6 V limit of the controller's pin.

At 3.6 V a blocked motor gives about 2.0 kg cm (calculated), which is the most [Pololu](https://www.pololu.com/product/5199) recommends for this gearbox.

The firmware stops a move when the battery rail sags below 3.1 V, and refuses to move below 3.45 V.

## Known issues

Found in a design review, not fixed in these files yet:

1. **Battery heat, smaller since v2.** On the room side of the curtain the cell should stay at about 34 C on a sunny day with 27 C in the
   room, and at about 43 C in a heat wave (estimates, nothing measured). Between 45 C (the cell's charging limit) and about 60 C still only
   the firmware stops charging. A firmware that hangs on a very hot day, or an NTC that comes off the cell, is not covered. Planned: a watchdog.
   A shorted NTC wire does the opposite: charging stops, and the robot switches off at dark until the next sun.
2. **Charging stops after 6 hours of light.** The [bq25185](https://www.ti.com/product/BQ25185) has a 6 h safety timer and the firmware never resets it.
   Planned: pulse /CE during the day.
3. **A second LED on the charger board** (orange, CHG) is lit while charging and takes about 15-20 mAh a day (calculated).
   Planned: remove it together with the green one.
4. **The roller can slip without being noticed.** With less friction than assumed it slips before the push is high enough to count as
   "blocked", so the robot loses its position. Planned: stronger springs and a better speed check.
5. **Numbers are too optimistic.** Closer estimates: about 25 mAh a day at 5 min contacts (not 18), about 70 days without sun (not 96),
   about 24 s per metre (not 20). At the 10.3 N design push the speed is at the "blocked" limit, so the x1.5 margin is not usable.
   A deep window recess can shade the panel, and a north window may give close to nothing. `docs/calculations.md` and the 3D page still show the old numbers.
6. **Empty battery.** Below 3.0 V the charger disconnects the cell from its load output, so USB on the XIAO probably cannot revive it. It needs sun or the charger's own USB-C.
7. **The cover bends** about 1.1-1.5 mm under the springs (calculated). It needs two more screws next to them.
8. **Springs:** the stiffness depends on the free length. For 20-28 N: 2.4-3.6 N/mm at 25 mm, 1.7-2.2 N/mm at 30 mm.
9. **The cover touches a screw post** next to the button: 4 mm3 of overlap at every rod size. The fit check does not test that pair,
   so its "ALL OK" does not cover it.

## What is in this folder

| Path | What | Rebuild with |
|---|---|---|
| `docs/calculations.md` | Push force, motor point, daily energy, solar yield, charge temperature, battery box and cable | `python3 calc/budget.py > docs/calculations.md` |
| `docs/parts.md` | Parts list with links, prices, board changes | by hand |
| `docs/hub-protocol.md` | What the robot says to the hub (the hub side is not written yet) | by hand |
| `electronics/schematic.png` / `.svg` | Wiring drawing | `uv run electronics/schematic.py` |
| `electronics/wiring.md` | Pin table and net list (same source as the drawing) | same |
| `cad/curtain_robot.py` | The parametric 3D model (CadQuery) | `uv run cad/curtain_robot.py [--rod 28] [--panel-drop 20] [--cable 5.6] [--fabric 0.8]` |
| `cad/out/*.stl`, `*.step` | Printable parts, plus one assembly per rod size and one of the battery box | same |
| `cad/fit_check.md` | Clash check at 15, 25 and 40 mm and of the battery box, and the hole to use for every rod size | same |
| `cad/out/view_*.png` | Pictures | `uv run cad/render.py` |
| `showcase/` | 3D web page: working, assembly, exploded and grip views. Open with `python3 -m http.server -d showcase` | meshes: `uv run cad/export_web.py` |
| `media/` | The recordings above | from `showcase/` |
| `firmware/` | PlatformIO project for the XIAO ESP32C6 | `cd firmware && pio run` ; tests: `./test/run.sh` |

## Design assumptions

- Round rods, 15-40 mm. One robot per curtain, the same unit left or right, alone or as a pair.
- More than 50 mm free above the rod. A light curtain: up to 1 kg on the rings, and the battery box with its cable is about 0.12 kg of that.
- A rod at least 2.1 m above the floor, so that the battery box can hang out of reach of small children.
- A 3D printer with a bed of 200 mm or more.
- Control by button, by its own schedule, or through a home hub over Wi-Fi. The hub side does not exist yet.

## The design in short

- **Drive:** a roller with two O-rings pushes up against the rod from below; the rod sits between the rings.
  The roller is on the motor shaft, on a sprung swing arm. Two yokes with V-shaped idlers on ball bearings hang
  over the rod and carry the weight. Each yoke leg is pinned with one M3 screw through one hole of a row
  (5 mm steps): that sets the rod size. Yoke S covers 15-22 mm, yoke L 23-40 mm (`cad/fit_check.md` has the table).
- **Electronics:** Seeed XIAO ESP32C6, Pololu 298:1 6 V gearmotor with encoder, Pololu DRV8838 driver,
  Adafruit bq25185 solar charger, one protected 18650 cell, 6 V 1 W panel, a 10 k NTC on the cell, one button.
  The motor runs straight from the cell: no boost converter.
- **Battery box:** cell, NTC and a 3 A fuse in a printed box on the room side of the curtain. One cable with four cores and a plug
  that comes apart. The box has a rail on its back that is as thick as the cable, so the same clips hold both on the fabric.
- **Firmware:** deep sleep almost always. Wakes on a timer (aligned to the clock), on the button, and for
  scheduled moves. Ends of travel are felt through the encoder (stall or sudden slow-down), there are no end switches.

Size: the body is 180 x 82.7 x 39 mm (160 without the bumpers), because the motor sits across the rod, directly on the roller.
A geared or belted layout could bring the depth to about 64 mm (not designed). The battery box is 24 x 34 x 99 mm.

## Numbers (from `docs/calculations.md`; estimates are marked there)

From before the review: see "Known issues", point 5.

- Push force needed: 6.9 N worst case, 10.3 N with margin. Spring clamp force 20-28 N.
- One metre of travel: about 20 s at 3.7 V (estimate).
- Sleep current 24 uA (datasheet values added up). Per day with a hub contact every 5 min and 2 moves: 18.3 mAh (estimate).
- No sun at all: about 96 days on a 2200 mAh cell at 5 min (estimate).
- Sun, worst month, behind glass (derate 0.3 is an estimate): south 124 mAh/day, east or west 64, north 14.
  A north window does not cover 5 min contacts in winter.

## Checked / not checked

Checked on a computer:

- `cad/curtain_robot.py`: boolean clash check of the pairs listed in `cad/fit_check.md` at rods 15, 25 and 40 mm, with the swing arm at both
  ends of its travel, and of every pair in the battery box: "FIT CHECK: ALL OK". Known issue 9 is a pair that is not on that list. Pictures looked at.
- `electronics/schematic.py`: every pin of the net list is on exactly one net and every net is drawn.
- `firmware`: compiles for `seeed_xiao_esp32c6` (flash 81 % of the default app partition).
  `firmware/test/run.sh`: 187 checks of the hardware-free logic pass (stall and obstacle detector, battery states,
  charge temperature gate, schedule incl. a daylight-saving change, hub reply parser).

Not checked (needs hardware):

- No part has been printed. Fits with bought parts come from maker drawings, not from parts in hand.
- The battery box has not hung on a curtain: grip of the clips, weight and temperature are calculated.
- The firmware has never run on a board. Motor direction, encoder sign, sleep current, the wake-up button,
  the held charge-off pin during sleep and the Wi-Fi link are all untested.
- The hub side of `docs/hub-protocol.md` does not exist, so hub control and pair sync by hub are untested end to end.
- Spring rate, friction values, energy per hub contact, solar derate and the daylight thresholds are estimates.

## Build notes

Charger board (Adafruit bq25185), before wiring:

1. Remove the green PWR LED (or its resistor). It hangs on the load rail and is lit on battery too: about 38 mAh/day.
2. Cut the TH jumper. The two NTC wires of the battery cable go to TH and to a GND pad of this board, not to the battery's minus wire.
   One more wire goes from TH through 10 k (R5) to the XIAO's GPIO4 pad (MTMS, back).
3. Solder a JST-PH lead of up to 10 cm to the two thick cores of the battery cable: the BATT plug takes thin leads only.

Wiring: `electronics/wiring.md`. The XIAO is fed on its BAT pads (back side) from the charger's LOAD output, up to 4.5 V.
The minus pad is next to "D8" and the plus pad is next to "D5" ([Seeed wiki](https://wiki.seeedstudio.com/xiao_esp32c6_getting_started/)). C3 is polarised: its plus side goes to VSYS.
That is inside the limits of the parts behind those pads: [SGM40567](https://www.sg-micro.com/product/SGM40567) 6 V maximum, [SGM6029](https://www.sg-micro.com/product/SGM6029) 5.5 V input
([XIAO schematic](https://files.seeedstudio.com/wiki/SeeedStudio-XIAO-ESP32C6/XIAO-ESP32-C6_v1.0_SCH_PDF_24028.pdf)).
The charger's USB-C is not reachable in the body; the XIAO's USB-C is, through the cover. Plugging USB into the XIAO
also charges the cell through the XIAO's own charger, without the temperature gate: do that at room temperature.

Printing: the STL files are already turned to their print orientation. PETG or ABS/ASA, not PLA: the body sits in a
sunny window. For the battery box a flame-retardant filament is better, for example [Prusament PETG V0](https://www.prusa3d.com/product/prusament-petg-v0/). Screws, bearings, springs and O-rings: `docs/parts.md`.

Battery box:

![The battery box closed, cut open and taken apart: cell with temperature sensor, fuse, cap with two screws, cable with plug](cad/out/view_battery_box.png)

1. Cut 10 cm of the battery cable and strip it so that 45 mm of the jacket stay: a short end for the plug, a long end for the box. Solder the female
   half of the plug to the short end. Lead the long end through the cap and put a zip tie around the jacket under it: the tie takes the pull, not the solder joints.
2. Solder the fuse into the plus wire and the NTC to the two thin wires. Tape the NTC to the cell, where the box has its channel.
3. Solder the pack's leads last. **Never solder directly onto a cell, and cut the pack's two leads one at a time:** cutters across both short the cell.
   Put heat-shrink tube over every joint.
4. Slide the cell in and close the cap with two M3 x 12 screws. The hole in the floor stays open: it lets gas out and helps to push the cell out.
5. In the robot the cable goes through the hole in the room-side wall, with a zip tie right behind the wall. Turn the head of the tie towards the cover:
   on the other side there is no room for it.
6. Check plus and minus at the plug with a meter. Plug the battery in last. **Never leave a USB plug on a battery cable.**

Fitting to a rod: look up the rod diameter in `cad/fit_check.md` ("Yoke and hole by rod diameter"), pin the yoke
legs in that hole, then set the two spring screws under the cover until the roller grips without slipping.

## Fitting to the curtain

Each end has a bumper plate with a slot behind it. Two ways to mount:

1. **Between the first two rings or eyelets (preferred).** The front bumper pushes ring 1 when closing, the back bumper
   pushes ring 2 when opening. Nothing to tie, and the curtain's edge closes fully. This is also how SwitchBot's manual
   mounts its rod robot ("between the first and the second ring").
   It needs about 270 mm of fabric between ring 1 and ring 2: the fabric goes around the robot on the room side, 261 mm
   from ring to ring plus some play. **Measure this first.** With clip rings you can choose it: put the first two clips
   270 mm apart. Sewn-in eyelets are usually closer together, then use way 2.
2. **In front of ring 1.** For closely spaced rings: a zip tie or cord through the slot holds ring 1 to the bumper. Works
   with any curtain, but the curtain's edge stays about 180 mm behind: two robots leave about 360 mm open in the middle.

Then the battery box:

1. Cut the cable to the rod's height above the floor minus 1.8 m, but never longer than 1 m. For a rod at 2.4 m that is 0.6 m.
2. Lead it from the robot over the top hem and down the room side, at least 50 mm behind the curtain's front edge, so that the sun does not reach the box.
3. From the window side, push a clip over fabric and cable every 15 cm. Start about 10 cm below the hem, because robot and fabric move a little against
   each other. Two more clips hold the box by the rail on its back. They are made for fabric about 0.5 mm thick: for another one print them with `--fabric`.
4. **Safety:** no loop and no loose piece of cable. The box must end at least 1.6 m above the floor: hanging cords can strangle small children
   ([CCPC on blind cords](https://www.ccpc.ie/consumers/product-safety/child-safety/window-blinds/)). The plug comes apart when somebody pulls on the box.

## Firmware

```
cd firmware
pio run -t upload        # XIAO on USB
pio device monitor       # console; type: help
```

- After power-on the console stays up for 60 s; while a computer is on the USB port the robot does not sleep.
- First steps on the console: `status`, `jog 20` (should move 20 mm towards closed; if it goes the other way: `invert`;
  if it stops with "wrong way": `encflip`), then `cal`.
- `cal` (or holding the button 4 s): runs to the open end, then to the closed end, and stores the travel.
  Where the curtain should stop before the rod's end (two curtains meeting), press the button at that spot
  during the second run.
- Button: short press = move the other way than last time; a press during a move stops it.
- `wifi <ssid> <password>` gives it the time (for the schedule) even without a hub. `tz <posix zone>` sets the zone.
- `sched add weekdays 07:30 100`, `sched add all 21:00 0`: open at 07:30 on weekdays, close at 21:00 every day.
- `dawn 100`, `dusk 0`: open when the panel sees daylight, close when it gets dark (thresholds are estimates).
- `hub <host> <port> <curtain-id> <64 hex key>`: pairs it with the hub (once the hub side exists).

Behaviour:

- **Stall / obstacle:** the motor task stops within about 0.3 s when the encoder stands still, or the speed drops
  below 40 % of the best speed of that move or below 30 % of the motor's no-load speed (both limits are estimates). It also stops on a time limit and when the cell sags below 3.1 V.
- **Low battery:** under 3.50 V it talks to the hub every 15 min at most; under 3.45 V it refuses to move and
  reports every 6 h. It recovers 0.1 V above each limit.
- **Charge temperature:** checked at least every 5 min in daylight with the NTC on the cell. Charging is switched off at
  45 C and above and at 0 C and below (cell datasheet limits), back on at 42 C / 3 C. The charger's own NTC window (2-60 C) stays as the backstop. The switch-off pin costs
  0.33 mA while it is active.
- **Two robots:** same clock and same schedule = they move in the same second. A hub command carries a start
  second for both. A button press on one robot reaches the other through the hub at its next contact
  (up to one contact interval later). Without a hub only the schedule and daylight triggers are in sync.

## Measure before building

1. Rod diameter: 15-40 mm fits.
2. Fabric length between the first two rings or eyelets: about 270 mm or more lets the robot sit between them, see "Fitting to the curtain".
   Smooth rings run better than ties.
3. Space between the rod's centre and the window, handles included: about 43 mm plus some play.
4. Rod height above the glass: the panel must look through glass. On a 25 mm rod the panel's cells sit 24-84 mm below the rod's centre.
   `--panel-drop` lowers it by up to 20 mm.
5. Which way the window faces, and how deep the recess is: both decide how much sun the panel gets.
6. Rod height above the floor: it decides how long the battery cable may be, see "Fitting to the curtain".
