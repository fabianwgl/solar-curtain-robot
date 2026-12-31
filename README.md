# Solar curtain robot

A DIY robot that rides on a curtain rod, pushes the curtain open and closed, and charges itself from a small solar
panel on the window side. One robot per curtain; two robots make a pair.

![Two robots close and open a pair of curtains](media/curtains.gif)

**Status: design v3, do not build it yet.** Nothing has been printed, wired or flashed. New in v3: an ordinary USB-C cable joins the robot
and the battery box, and it unplugs at both ends. The charger moved into the box, so a phone charger can fill the box too.
Reviews found other problems that are not fixed yet. Read "Known issues" first.

## How it works

These are recordings of the 3D simulation in `showcase/`, not of a real robot. The printed parts are the real CAD files. The curtain moves
are sped up about 6 times.

**It pushes the rings.** The robot sits between the first two rings. Closing, the front bumper pushes ring 1.
Opening, the rear bumper pushes ring 2. The solar panel faces the window.

![Close-up of one robot pushing the curtain rings along the rod](media/closeup.gif)

**The battery hangs in the shade.** A lithium cell must not be charged above 45 C. So only the robot and its panel sit in the
sun; cell and charger hang on the room side, on a USB-C cable of up to 1 m. Printed clips hold box and cable on the fabric, without holes.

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
| Solar panel to regulator | panel rated 6 V; about 4.8 V while charging, because the charger pulls it down (estimate) | up to 167 mA in full sun |
| USB-C cable in the sun, robot to box | 4.0-5.0 V, never above 5.15 V | up to 167 mA |
| USB-C cable without sun, box to robot | the cell's voltage, 3.0-4.2 V | same as the robot |
| Battery cell | 3.0 V empty, 4.2 V full | charged with what the panel gives, the board's limit is 500 mA |
| From the cell to the robot, everything together | loses about 0.25 V while moving, up to 0.5 V when the motor is stalled | the charger cuts the battery off at about 3.1 A |
| Controller, encoder and all signals | 3.3 V | robot and box asleep: 63 uA (datasheet values added up). Radio on: about 80 mA on average (estimate), peaks up to 354 mA |
| Motor | up to 3.6 V on average, switched at 20 kHz straight from the supply | about 0.4 A moving, about 0.9 A stalled (estimates). Driver limit 1.7 A |
| Temperature sensor on the cell | 0.26 V at 25 C, 0.115 V at 45 C, where the charger stops | 38 uA from the charger |
| Battery measurement | half the supply voltage, 1.5-2.5 V. For the cell's own voltage the robot turns the panel off for a moment | about 1 uA |
| Panel measurement | panel voltage / 3.2, so 1.9 V at 6 V and about 1.5 V while charging | about 2 uA |

Use a 6 V panel only. Above about 11.5 V the panel measurement goes over the 3.6 V limit of the controller's pin.

At 3.6 V a blocked motor gives about 2.0 kg cm (calculated), which is the most [Pololu](https://www.pololu.com/product/5199) recommends for this gearbox.

The firmware stops a move when the supply sags below 3.05 V, and refuses to move when the cell is below 3.55 V.

## Known issues

From design reviews and from the work on v3. Points 4, 5, 7 and 8 are not fixed in these files yet:

1. **Battery heat, mostly settled in v3.** The box should stay at about 36 C on a sunny day with 27 C in the room, and at about 45 C in a heat wave
   (estimates, nothing measured). The charger now stops by itself at about 45 C, also when the firmware hangs; with all tolerances somewhere
   between 41 and 49 C. Not covered: an NTC that comes off the cell. Above about 51 C, or with a shorted NTC wire, the box switches off when the sun goes, until the next sun.
2. **The charger's 6 h timer, not tested.** The [bq25185](https://www.ti.com/product/BQ25185) stops charging after 6 hours of light. The firmware now turns the panel off
   for a moment once an hour to read the cell, which should restart that timer.
3. **USB-C chargers may refuse the box.** They start only when they find no voltage on the cable, and the box puts the cell's voltage there.
   A charger with a USB-A socket and an A-to-C cable always works. Harmless in every case.
4. **The roller can slip without being noticed.** With less friction than assumed it slips before the push is high enough to count as
   "blocked", so the robot loses its position. Planned: stronger springs and a better speed check.
5. **Some numbers are still optimistic.** The review expected more energy per radio contact than `docs/calculations.md` does.
   At the 10.3 N design push the speed is at the "blocked" limit, so the x1.5 margin is not usable.
   A deep window recess can shade the panel, and a north window may give close to nothing.
6. **Empty battery.** Below 3.0 V the charger disconnects the cell. It needs sun, or a phone charger on the box. USB on the XIAO is only for flashing.
7. **The cover bends** about 1.1-1.5 mm under the springs (calculated). It needs two more screws next to them.
8. **Springs:** the stiffness depends on the free length. For 20-28 N: 2.4-3.6 N/mm at 25 mm, 1.7-2.2 N/mm at 30 mm.
9. **Button mount / screw post, fixed in CAD.** A relief in the raised button mount provides 0.5 mm radial clearance without
   moving the screw or button. The fit check now checks the body against the cover and the radial clearance around every post.
   Not yet verified on a physical print.

## What is in this folder

| Path | What | Rebuild with |
|---|---|---|
| `docs/calculations.md` | Push force, motor point, daily energy, solar yield, charge temperature, voltages on the USB-C cable, battery box | `python3 calc/budget.py > docs/calculations.md` |
| `docs/parts.md` | Parts list with links, prices, board changes | by hand |
| `docs/hub-protocol.md` | What the robot says to the hub (the hub side is not written yet) | by hand |
| `electronics/schematic.png` / `.svg` | Wiring drawing | `uv run electronics/schematic.py` |
| `electronics/wiring.md` | Pin table and net list (same source as the drawing) | same |
| `cad/curtain_robot.py` | The parametric 3D model (CadQuery) | `uv run cad/curtain_robot.py [--rod 28] [--panel-drop 20] [--cable 4.5] [--fabric 0.8]` |
| `cad/out/*.stl`, `*.step` | Printable parts, plus one assembly per rod size and one of the battery box | same |
| `cad/fit_check.md` | Clash check at 15, 25 and 40 mm and of the battery box, and the hole to use for every rod size | same |
| `cad/out/view_*.png` | Pictures | `uv run cad/render.py` |
| `showcase/` | 3D web page: working, assembly, exploded and grip views. Open with `python3 -m http.server -d showcase` | meshes: `uv run cad/export_web.py` |
| `media/` | The recordings above | from `showcase/` |
| `firmware/` | PlatformIO project for the XIAO ESP32C6 | `cd firmware && pio run` ; tests: `./test/run.sh` |

## Design assumptions

- Round rods, 15-40 mm. One robot per curtain, the same unit left or right, alone or as a pair.
- More than 50 mm free above the rod. A light curtain: up to 1 kg on the rings, and the battery box with its cable is about 0.14 kg of that.
- A rod at least 2.25 m above the floor, so that the battery box can hang out of reach of small children.
- A 3D printer with a bed of 200 mm or more.
- Control by button, by its own schedule, or through a home hub over Wi-Fi. The hub side does not exist yet.

## The design in short

- **Drive:** a roller with two O-rings pushes up against the rod from below; the rod sits between the rings.
  The roller is on the motor shaft, on a sprung swing arm. Two yokes with V-shaped idlers on ball bearings hang
  over the rod and carry the weight. Each yoke leg is pinned with one M3 screw through one hole of a row
  (5 mm steps): that sets the rod size. Yoke S covers 15-22 mm, yoke L 23-40 mm (`cad/fit_check.md` has the table).
- **Electronics:** Seeed XIAO ESP32C6, Pololu 298:1 6 V gearmotor with encoder, Pololu DRV8838 driver,
  Adafruit bq25185 solar charger, one protected 18650 cell, 6 V 1 W panel with a 5 V regulator, a 6.8 k NTC on the cell, one button.
  The motor runs straight from the supply: no boost converter.
- **Battery box:** cell, charger, NTC and a 3 A fuse in a printed box on the room side of the curtain, with one USB-C socket. In the sun the robot feeds the cable
  with 5 V, otherwise the box feeds it with the cell's voltage. Two one-way switches keep the two sources apart, so nothing but the charger ever
  puts current into the cell. The box has a rail on its back that is as thick as the cable, so the same clips hold both on the fabric.
- **Firmware:** deep sleep almost always. Wakes on a timer (aligned to the clock), on the button, and for
  scheduled moves. Ends of travel are felt through the encoder (stall or sudden slow-down), there are no end switches.

Size: the body is 180 x 82.7 x 39 mm (160 without the bumpers), because the motor sits across the rod, directly on the roller.
A geared or belted layout could bring the depth to about 64 mm (not designed). The battery box is 38 x 32 x 111 mm.

## Numbers (from `docs/calculations.md`; estimates are marked there)

See "Known issues", point 5.

- Push force needed: 6.9 N worst case, 10.3 N with margin. Spring clamp force 20-28 N.
- One metre of travel: about 23 s at 3.7 V (estimate).
- Sleep current 63 uA (datasheet values added up). Per day with a hub contact every 5 min and 2 moves: 19.7 mAh (estimate).
- No sun at all: about 89 days on a 2200 mAh cell at 5 min (estimate).
- Sun, worst month, behind glass (derate 0.3 is an estimate): south 124 mAh/day, east or west 64, north 14.
  A north window does not cover 5 min contacts in winter.

## Checked / not checked

Checked on a computer:

- `cad/curtain_robot.py`: boolean clash check of the pairs listed in `cad/fit_check.md` at rods 15, 25 and 40 mm, with the swing arm at both
  ends of its travel, and of every pair in the battery box: "FIT CHECK: ALL OK". Known issue 9 is a pair that is not on that list. Pictures looked at.
- `electronics/schematic.py`: every pin of the net list is on exactly one net and every net is drawn.
- `firmware`: compiles for `seeed_xiao_esp32c6` (flash 81 % of the default app partition).
  `firmware/test/run.sh`: 182 checks of the hardware-free logic pass (stall and obstacle detector, battery states,
  when to read the cell, schedule incl. a daylight-saving change, hub reply parser).

Not checked (needs hardware):

- No part has been printed. Fits with bought parts come from maker drawings, not from parts in hand.
- The battery box has not hung on a curtain: grip of the clips, weight and temperature are calculated.
- Nothing has run over the USB-C cable: voltages, losses, the one-way switches and the stop at 45 C are calculated from datasheets.
- The firmware has never run on a board. Motor direction, encoder sign, sleep current, the wake-up button,
  turning the panel off to read the cell, and the Wi-Fi link are all untested.
- The hub side of `docs/hub-protocol.md` does not exist, so hub control and pair sync by hub are untested end to end.
- Spring rate, friction values, energy per hub contact, solar derate and the daylight thresholds are estimates.

## Build notes

Charger board (Adafruit bq25185), before wiring:

1. Remove both LEDs, the green one (PWR) and the orange one (CHG). They hang on the load rail: about 38 mAh a day for the green one, 15-20 for the orange one.
2. Cut the TH jumper. The two NTC wires go to TH and to a GND pad of this board. Use the 6.8 k NTC from the parts list: with a usual 10 k one the charger
   only stops at 60 C.
3. A wire from the output of U4 goes to the pad of diode D2 that faces the USB-C socket, the end **without** the stripe.

Wiring: `electronics/wiring.md`. The XIAO is fed on its BAT pads (back side) from the USB-C socket's board, up to 5.15 V.
The minus pad is next to "D8" and the plus pad is next to "D5" ([Seeed wiki](https://wiki.seeedstudio.com/xiao_esp32c6_getting_started/)). C3 is polarised: its plus side goes to VLINK.
That is inside the limits of the parts behind those pads: [SGM40567](https://www.sg-micro.com/product/SGM40567) 6 V maximum, [SGM6029](https://www.sg-micro.com/product/SGM6029) 5.5 V input
([XIAO schematic](https://files.seeedstudio.com/wiki/SeeedStudio-XIAO-ESP32C6/XIAO-ESP32-C6_v1.0_SCH_PDF_24028.pdf)).
Three USB-C sockets, three jobs: the one in the robot's wall and the one on the box belong to the cable, the one on the XIAO, through the cover, is for flashing.

Printing: the STL files are already turned to their print orientation. PETG or ABS/ASA, not PLA: the body sits in a
sunny window. For the battery box a flame-retardant filament is better, for example [Prusament PETG V0](https://www.prusa3d.com/product/prusament-petg-v0/). Screws, bearings, springs and O-rings: `docs/parts.md`.

Battery box:

![The battery box closed, cut open and taken apart: cell with temperature sensor, fuse and one-way switch, charger board, cap with two screws, USB-C plug](cad/out/view_battery_box.png)

1. The box has a channel on each side of the cell. Tape the NTC to the cell where one channel is. Fuse and one-way switch U4 (on its adapter, with C7) go into the other one.
2. Solder the pack's leads last. **Never solder directly onto a cell, and cut the pack's two leads one at a time:** cutters across both short the cell.
   Put heat-shrink tube over every joint.
3. Before the board goes in, check with a meter: plus and minus at the BATT plug, and the cell's voltage at the plus of the USB-C socket.
4. Slide the cell in, then the charger board into its grooves, USB-C socket up. The wires fold into the 10 mm between the two.
5. Close the cap with two M3 x 12 screws. It holds the board down. The hole in the floor stays open: it lets gas out and helps to push the cell out.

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

1. Choose the cable: 0.5 m for a rod 2.25 m or more above the floor, 1 m for a rod 2.75 m or more above it, never longer. Plug it into the robot.
2. Lead it from the robot over the top hem and down the room side, at least 50 mm behind the curtain's front edge, so that the sun does not reach the box.
3. From the window side, push a clip over fabric and cable every 15 cm. Start about 10 cm below the hem, because robot and fabric move a little against
   each other. Two more clips hold the box by the rail on its back. They are made for fabric about 0.5 mm thick: for another one print them with `--fabric`.
4. **Safety:** no loop and no loose piece of cable. The box must end at least 1.6 m above the floor: hanging cords can strangle small children
   ([CCPC on blind cords](https://www.ccpc.ie/consumers/product-safety/child-safety/window-blinds/)). The plugs come apart when somebody pulls on the box, but only at 6-20 N (USB-C specification). They do not replace the height and the clips.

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
  below 40 % of the best speed of that move or below 30 % of the motor's no-load speed (both limits are estimates). It also stops on a time limit and when the supply sags below 3.05 V.
- **Low battery:** when the cell is under 3.60 V it talks to the hub every 15 min at most; under 3.55 V it refuses to move and
  reports every 6 h. It recovers 0.1 V above each limit.
- **Charging:** the charger in the box does it alone, and stops by itself at about 45 C and -4 C. The robot has no data wire to it. Once an hour in the light,
  and before a move, it turns the panel off for less than 0.1 s to read the cell. While the motor runs the panel is off too.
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
6. Rod height above the floor: it decides how long the USB-C cable may be, see "Fitting to the curtain".
