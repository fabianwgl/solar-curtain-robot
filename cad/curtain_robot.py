# /// script
# requires-python = ">=3.10,<3.13"
# dependencies = ["cadquery==2.8.0"]
# ///
"""Solar curtain robot: parametric CAD (CadQuery).

    uv run cad/curtain_robot.py                # build, check fit at 15/25/40 mm, export STL + STEP
    uv run cad/curtain_robot.py --rod 28       # also export an assembly for a 28 mm rod
    uv run cad/curtain_robot.py --check-only   # fit check only, no files
    uv run cad/curtain_robot.py --cable 5.6 --fabric 0.8   # rail and clips for another cable or a thicker curtain

Frame: X along the rod, Y across it (-Y = window side, +Y = room side), Z up.
Origin: drive roller axis with the swing arm at mid travel. Units: mm.

v3, not printed yet: cell and charger sit in a box on the room side of the curtain, on a USB-C cable with a socket at each end
(sections "USB-C" and "battery box").
Bought-part sizes come from maker drawings (docs/parts.md).
"""
from __future__ import annotations

import argparse
import json
import math
from pathlib import Path

import cadquery as cq
from cadquery import Vector as V

HERE = Path(__file__).resolve().parent
OUT = HERE / "out"

# ------------------------------------------------------------------ bought parts (sources: docs/parts.md)
# Pololu micro metal gearmotor with 12 CPR encoder, side connector (#5199), drawing of 03 April 2024
MOTOR_W, MOTOR_H = 10.0, 12.0      # gearbox face: 10 mm along X here, 12 mm along Z (M1.6 holes 4.5 mm above/below the shaft)
MOTOR_OL = 32.5                    # overall length without shaft (max)
MOTOR_ENC_L = 8.0                  # encoder section at the back
MOTOR_ENC_W, MOTOR_ENC_H = 14.0, 13.6   # encoder + connector envelope (connector adds 4 mm on one 12 mm side)
SHAFT_D, SHAFT_FLAT, SHAFT_L = 3.0, 2.5, 10.0
SHAFT_BOSS_D = 4.0
# 623ZZ bearing
BRG_ID, BRG_OD, BRG_W = 3.0, 10.0, 4.0
# O-ring 16 x 3 (two on the drive roller)
ORING_ID, ORING_CS = 16.0, 3.0
# 18650 pack with PCM and JST-PH lead (Adafruit 1781: 69 x 18 mm)
CELL_D, CELL_L = 18.4, 69.0
# Adafruit bq25185 charger #6091: 1.25 x 1.00 in, holes on 1.05 x 0.80 in
CHG_L, CHG_W, CHG_T = 31.75, 25.4, 7.2
PCB_T = 1.6
CHG_MOUTH = 1.02                    # its USB-C socket sticks out over the long edge (board file)
CHG_JST = (4.45, 8.0, 0.68, 8.18)   # battery and load sockets: distance from the middle, width, from/to above the lower edge
# USB-C socket on a small board: Adafruit #4090, 0.8 x 0.55 in. The socket's mouth is flush with the board's edge (board file)
USB_L, USB_W = 20.32, 13.97
USB_HOLE_X, USB_HOLE_Y = 7.62, 2.54     # its two 2.5 mm holes: from the middle, and behind the front edge
USB_SHELL_W, USB_SHELL_T, USB_SHELL_L = 8.94, 3.26, 7.35
USB_BODY_W, USB_BODY_T = 12.35, 6.5     # largest plug body that the USB-C rules allow
# one-way switch on a SOT-23 adapter: SparkFun BOB-00717, 0.34 x 0.46 in, about 2.7 mm thick with the chip
SW_L, SW_W, SW_T = 11.7, 8.64, 2.7
# regulator and one-way switch in the robot, on a piece of perfboard (own estimate of the space)
PWR_L, PWR_W, PWR_T = 25.0, 20.0, 9.0
# Seeed XIAO ESP32C6: 21 x 17.8 mm
XIAO_L, XIAO_W = 21.0, 17.8
# Pololu DRV8838 carrier #2990: 0.5 x 0.4 in
DRV_L, DRV_W = 12.7, 10.16
# fuse in the battery box: Littelfuse PICO II 3 A (0251003)
FUSE_D, FUSE_L = 2.8, 7.11
# solar panel 6 V 1 W: 110 x 60 x 3 mm
PANEL_L, PANEL_H, PANEL_T = 110.0, 60.0, 3.0

# ------------------------------------------------------------------ design parameters
C = ORING_CS / 2.0
R_T = 10.0                  # O-ring centre-line radius when seated (groove dia 17: 6 % stretch)
RING_S = 12.0               # spacing of the two O-rings
ROLLER_W = 19.0
ROLLER_WAIST_R = 7.0
ROLLER_FLANGE_R = R_T - 0.3 * C

ALPHA = math.radians(25.0)  # idler spool flank angle from its axis
IDLER_RW = 5.0              # spool waist radius
SPOOL_W = 39.6

PIVOT_X, PIVOT_Z = -32.0, -4.0     # swing-arm pivot axis (along Y)
SPRING_X = -18.0                   # two compression springs under the rear crossbar
SPRING_Y = 5.0
SPRING_PIN_D = 5.0                 # guide pin: fits inside springs of 8 to 9 mm outside, up to 1.3 mm wire
TRAVEL_UP, TRAVEL_DOWN = 5.0, -6.0  # roller axis travel limits

# body (shell + bottom cover)
BX = 80.0                   # half length
BY0, BY1 = -33.7, 49.0      # window side, room side
Z_TOP = 3.0                 # top of the top plate
PLATE_T = 2.0
Z_IN_TOP = Z_TOP - PLATE_T  # inner ceiling (+1)
Z_FLOOR = -34.0             # inner floor = top of the cover
COVER_T = 2.0
COVER_BOSS_R = 3.5          # radius of the M3 cover screw posts
COVER_BOSS_CLEARANCE = 0.5  # radial clearance to raised features on the cover
WALL_END, WALL_WIN, WALL_ROOM = 3.0, 3.0, 2.4
X_IN = BX - WALL_END
Y_IN0, Y_IN1 = BY0 + WALL_WIN, BY1 - WALL_ROOM

# yokes (one near each end)
YOKE_X = 70.8
LEG_X, LEG_Y = 12.0, 8.0
LEG_YC = 26.5               # leg centre; inner faces at 22.5 leave 2.5 mm beside a 40 mm rod
FIT = 0.2                   # sliding clearance per side
Z_PIN = -3.0                # height of the pin screw through socket and leg
HOLES_S = [30.0, 35.0, 40.0, 45.0]   # yoke S: used for rods 15-22 mm. Hole distance below the idler axle
HOLES_L = [45.0, 50.0, 55.0, 60.0]   # yoke L: used for rods 23-40 mm
BRIDGE_Z0, BRIDGE_T = 15.5, 4.0      # yoke bridge above the idler axle
AXLE_BOSS = 2.6                      # cone on each leg that touches only the bearing's inner ring
LEG_TAIL = 15.0                      # leg length below its lowest hole (deeper hold in the socket)

# curtain bumpers: one on each end, so the unit works left or right. They push the curtain rings (their lower part hangs
# in front of the plate) and a zip tie or cord fits around the plate through the slot behind it.
BUMP_X = 90.0               # outer face; must stick out further than the idler spools
BUMP_Y = 14.0               # half width
BUMP_T = 3.0

# USB-C: a socket in the robot's room-side wall and one in the cap of the battery box. The plug's body goes a little way into
# the opening, so the plastic takes the sideways load and not the socket.
USB_X, USB_Z = 40.0, -6.0           # axis of the socket in the robot
USB_GAP = 0.3                       # around the largest allowed plug body

# battery box: hangs on the room side of the curtain, in its shade (docs/calculations.md, section 7).
# Its own frame: Z up, origin on the cell's axis at the outer floor, -Y = the curtain, +Y = the room.
CABLE_D = 3.8               # USB-C cable, 5 A (--cable for another one). Clips and rail are made for it
FABRIC_T = 0.5              # curtain fabric under the clips (--fabric for another one)
POD_W, POD_D, POD_R = 38.0, 24.0, 4.0       # outside width and depth, corner radius
POD_BORE = 19.4                     # for a cell of up to 18.5 mm
POD_FLOOR = 2.0
POD_CELL_ROOM, POD_WIRE_ROOM = 70.0, 10.0   # length for the cell, and above it for plugs and wires under the charger board
POD_SIDE_X, POD_SIDE_Y = 14.4, 6.0  # channels left and right of the cell (half sizes): NTC and wires; fuse and one-way switch
CHG_Z = POD_FLOOR + POD_CELL_ROOM + POD_WIRE_ROOM   # lower edge of the charger board, which stands upright with its USB-C up
POD_H = CHG_Z + CHG_W + 0.2         # the cap holds the board down
POD_IN_X, POD_IN_Y = 16.3, 9.7      # room above the cell (half sizes)
CHG_GRIP = 1.3                      # how far the grooves reach over the edges of the board
POD_SCREW_X, POD_SCREW_Y = 15.2, 8.4    # cap screws, in two opposite corners
CAP_T = 3.0                         # cap plate
RAIL_OFF = 4.5                      # centre of the round rail behind the box: room for a clip, and an air gap to the warm fabric
CLIP_W, CLIP_T = 12.0, 1.1
CLIP_ARM = math.radians(120.0)      # each arm of the clip reaches this far around the rail or the cable
CLIP_ZONES = (8.0, 84.0)            # lower edge of the two clips on the rail

# parts placed inside
DRV_X, DRV_Y = 22.0, 18.0           # motor driver, on foam tape under the top plate
PWR_X, PWR_Y = 27.0, -22.0          # regulator board, same
XIAO_X, XIAO_Y0 = 40.0, 10.4


# ------------------------------------------------------------------ geometry helpers
def box(x0, x1, y0, y1, z0, z1):
    return cq.Solid.makeBox(x1 - x0, y1 - y0, z1 - z0, V(x0, y0, z0))


def cyl_x(r, x0, x1, y, z):
    return cq.Solid.makeCylinder(r, x1 - x0, V(x0, y, z), V(1, 0, 0))


def cyl_y(r, y0, y1, x, z):
    return cq.Solid.makeCylinder(r, y1 - y0, V(x, y0, z), V(0, 1, 0))


def cyl_z(r, z0, z1, x, y):
    return cq.Solid.makeCylinder(r, z1 - z0, V(x, y, z0), V(0, 0, 1))


def prism_y(points_xz, y0, y1):
    """Extrude a polygon given in (x, z) along Y."""
    wire = cq.Wire.makePolygon([V(x, y0, z) for x, z in points_xz], close=True)
    face = cq.Face.makeFromWires(wire)
    return cq.Solid.extrudeLinear(face, V(0, y1 - y0, 0))


def prism_x(points_yz, x0, x1):
    wire = cq.Wire.makePolygon([V(x0, y, z) for y, z in points_yz], close=True)
    face = cq.Face.makeFromWires(wire)
    return cq.Solid.extrudeLinear(face, V(x1 - x0, 0, 0))


def hex_z(af, z0, z1, x, y):
    r = af / math.sqrt(3.0)
    pts = [V(x + r * math.cos(math.radians(a)), y + r * math.sin(math.radians(a)), z0) for a in range(0, 360, 60)]
    face = cq.Face.makeFromWires(cq.Wire.makePolygon(pts, close=True))
    return cq.Solid.extrudeLinear(face, V(0, 0, z1 - z0))


def fuse(first, *rest):
    return first.fuse(*rest).clean() if rest else first


def cut(first, *rest):
    return first.cut(*rest).clean() if rest else first


def common_volume(a, b):
    try:
        return a.intersect(b).Volume()
    except Exception:
        return 0.0


# ------------------------------------------------------------------ rod geometry
def rod_centre_above_roller(d):
    """Rod centre height above the drive roller axis (rod rests on both O-rings)."""
    return R_T + math.sqrt((d / 2.0 + C) ** 2 - (RING_S / 2.0) ** 2)


def idler_axle_above_rod(d):
    """Idler spool axis height above the rod centre (rod touches both flanks)."""
    return IDLER_RW + (d / 2.0) / math.cos(ALPHA)


def pick_hole(d, holes, target=-1.5):
    """Leg hole to use for a rod: returns (hole, roller deflection), or None if out of range."""
    best = None
    for h in holes:
        rz = h + Z_PIN - rod_centre_above_roller(d) - idler_axle_above_rod(d)
        if TRAVEL_DOWN + 0.5 <= rz <= TRAVEL_UP - 2.0:      # keep >= 2 mm of preload travel
            if best is None or abs(rz - target) < abs(best[1] - target):
                best = (h, rz)
    return best


def arm_angle(rz):
    """Arm rotation (rad) that moves the roller axis up by rz."""
    dx, dz = -PIVOT_X, -PIVOT_Z
    phi = rz / dx
    for _ in range(30):
        f = dx * math.sin(phi) + dz * (math.cos(phi) - 1.0) - rz
        phi -= f / (dx * math.cos(phi) - dz * math.sin(phi))
    return phi


def place_arm(shape, rz):
    """Rotate something that rides on the swing arm."""
    if abs(rz) < 1e-9:
        return shape
    return shape.rotate(V(PIVOT_X, 0, PIVOT_Z), V(PIVOT_X, 1, PIVOT_Z), -math.degrees(arm_angle(rz)))


# ------------------------------------------------------------------ printed parts
CHEEK_A = (10.0, 12.5)      # y range, motor side
CHEEK_B = (-15.0, -10.0)    # y range, bearing side
CHEEK_PROFILE = [(-36, -7), (12, -7), (14, -10), (23, -10), (23, -7.7), (18, -7.7), (18, -2),
                 (9, 7.5), (-9, 7.5), (-13, -1), (-36, -1)]
CRADLE_Y1 = 36.0


def make_roller():
    hub = fuse(
        cyl_y(ROLLER_WAIST_R, -ROLLER_W / 2, ROLLER_W / 2, 0, 0),
        cyl_y(ROLLER_FLANGE_R, -ROLLER_W / 2, -RING_S / 2 + C + 0.6, 0, 0),
        cyl_y(ROLLER_FLANGE_R, RING_S / 2 - C - 0.6, ROLLER_W / 2, 0, 0),
        cyl_y(2.5, -ROLLER_W / 2 - 1.3, -ROLLER_W / 2, 0, 0),          # boss against the bearing inner ring
    )
    grooves = [cq.Solid.makeTorus(R_T, C + 0.05, V(0, s * RING_S / 2, 0), V(0, 1, 0)) for s in (-1, 1)]
    # D bore for the motor shaft (from +Y), pilot hole for the M3 axle screw (from -Y)
    dbore = cyl_y(SHAFT_D / 2 + 0.1, ROLLER_W / 2 - 7.2, ROLLER_W / 2, 0, 0).intersect(
        box(-3, 3, ROLLER_W / 2 - 7.2, ROLLER_W / 2, -3, SHAFT_FLAT - SHAFT_D / 2 + 0.15))
    pilot = cyl_y(1.3, -ROLLER_W / 2 - 1.3, -0.8, 0, 0)
    return cut(hub, *grooves, dbore, pilot)


def make_orings():
    return [cq.Solid.makeTorus(R_T, C, V(0, s * RING_S / 2, 0), V(0, 1, 0)) for s in (-1, 1)]


def make_arm():
    cheek_a = prism_y(CHEEK_PROFILE, *CHEEK_A)
    cheek_b = prism_y(CHEEK_PROFILE, *CHEEK_B)
    trun_a = cyl_y(3.0, CHEEK_A[1], CHEEK_A[1] + 5.0, PIVOT_X, PIVOT_Z)
    trun_b = cyl_y(3.0, CHEEK_B[0] - 5.0, CHEEK_B[0], PIVOT_X, PIVOT_Z)
    rear_bar = box(-23.5, -12.5, CHEEK_B[1], CHEEK_A[0], -7, -1)
    front_tie = box(13, 17, CHEEK_B[1], CHEEK_A[0], -7, -4)
    # motor cradle: floor + two side walls, notched for a zip tie
    floor = box(-7.5, 7.5, CHEEK_A[1], CRADLE_Y1, -7.3, -MOTOR_H / 2 - 0.1)
    wall1 = box(-7.5, -MOTOR_W / 2 - 0.1, CHEEK_A[1], CRADLE_Y1, -7.3, 2.0)
    wall2 = box(MOTOR_W / 2 + 0.1, 7.5, CHEEK_A[1], CRADLE_Y1, -7.3, 2.0)
    arm = fuse(cheek_a, cheek_b, trun_a, trun_b, rear_bar, front_tie, floor, wall1, wall2)
    cuts = [
        cyl_y(SHAFT_BOSS_D / 2 + 0.3, CHEEK_A[0] - 1, CHEEK_A[1] + 1, 0, 0),         # shaft + boss through cheek A
        cyl_y(BRG_OD / 2 + 0.05, CHEEK_B[0] - 1, CHEEK_B[0] + BRG_W + 0.2, 0, 0),    # bearing pocket, from outside
        cyl_y(3.5, CHEEK_B[0], CHEEK_B[1] + 1, 0, 0),                                # hole through the lip
        box(-8, 8, 26.0, 29.5, -MOTOR_H / 2 - 0.1, 3.0),                             # zip-tie notch in the walls
        cyl_z(4.8, -7.5, -4.5, SPRING_X, SPRING_Y),                                  # spring seats
        cyl_z(4.8, -7.5, -4.5, SPRING_X, -SPRING_Y),
    ]
    return cut(arm, *cuts)


def make_motor():
    y0 = CHEEK_A[1]
    body = box(-MOTOR_W / 2, MOTOR_W / 2, y0, y0 + MOTOR_OL - MOTOR_ENC_L, -MOTOR_H / 2, MOTOR_H / 2)
    enc = box(-MOTOR_W / 2, -MOTOR_W / 2 + MOTOR_ENC_W, y0 + MOTOR_OL - MOTOR_ENC_L, y0 + MOTOR_OL,
              -MOTOR_ENC_H / 2, MOTOR_ENC_H / 2)                                     # connector points to +X
    shaft = cyl_y(SHAFT_D / 2, y0 - SHAFT_L, y0, 0, 0)
    return fuse(body, enc, shaft)


def make_body():
    outer = (cq.Workplane("XY").workplane(offset=Z_FLOOR).center(0, (BY0 + BY1) / 2)
             .rect(2 * BX, BY1 - BY0).extrude(Z_TOP - Z_FLOOR).edges("|Z").fillet(3.0)).val()
    shell = cut(outer, box(-X_IN, X_IN, Y_IN0, Y_IN1, Z_FLOOR - 1, Z_IN_TOP))
    add, sub = [], []

    # yoke sockets: thread block towards the middle, thin wall towards the rod
    sx0 = YOKE_X - LEG_X / 2 - FIT          # socket inner, X
    for sx in (-1, 1):
        for sy in (-1, 1):
            ya, yb = sorted((sy * (LEG_YC - LEG_Y / 2 - FIT), sy * (LEG_YC + LEG_Y / 2 + FIT)))
            xa, xb = sorted((sx * (sx0 - 4.0), sx * X_IN))
            add.append(box(xa, xb, max(ya - 2.0, Y_IN0), min(yb + 2.0, Y_IN1), Z_FLOOR, Z_IN_TOP))
            xi0, xi1 = sorted((sx * sx0, sx * (X_IN + 0.0)))
            sub.append(box(xi0, xi1, ya, yb, Z_FLOOR - 1, Z_TOP + 1))
            # pin screw: clearance through the end wall, pilot in the thread block
            xo0, xo1 = sorted((sx * (X_IN - 0.5), sx * (BX + 1)))
            sub.append(cyl_x(1.7, xo0, xo1, sy * LEG_YC, Z_PIN))
            xp0, xp1 = sorted((sx * (sx0 - 4.5), sx * (sx0 + 0.5)))
            sub.append(cyl_x(1.35, xp0, xp1, sy * LEG_YC, Z_PIN))

    # trunnion pedestals (saddle closed at the top: the springs push the arm up into it)
    for y0, y1 in ((CHEEK_A[1] + 0.2, CHEEK_A[1] + 5.0), (CHEEK_B[0] - 4.8, CHEEK_B[0] - 0.2)):
        add.append(box(PIVOT_X - 6, PIVOT_X + 5, y0, y1, -10, Z_IN_TOP))
        sub.append(cyl_y(3.15, y0 - 1, y1 + 1, PIVOT_X, PIVOT_Z))
        sub.append(box(PIVOT_X - 3.15, PIVOT_X + 3.15, y0 - 1, y1 + 1, -11, PIVOT_Z))

    # curtain bumpers
    assert BUMP_X > YOKE_X + IDLER_RW + SPOOL_W / 2 * math.tan(ALPHA) + 2.0, "the spools would touch the curtain rings"
    for sx in (-1, 1):
        xa, xb = sorted((sx * (BUMP_X - BUMP_T), sx * BUMP_X))
        add.append(box(xa, xb, -BUMP_Y, BUMP_Y, Z_FLOOR, Z_TOP))
        xa, xb = sorted((sx * (BX - 1.0), sx * (BUMP_X - BUMP_T)))
        for sy in (-1, 1):
            ya, yb = sorted((sy * (BUMP_Y - BUMP_T), sy * BUMP_Y))
            add.append(box(xa, xb, ya, yb, Z_FLOOR, Z_TOP))

    # bosses for the cover screws (M3 thread-forming)
    boss_xy = cover_screw_positions()
    for x, y in boss_xy:
        add.append(cyl_z(COVER_BOSS_R, Z_FLOOR, Z_IN_TOP, x, y))
        sub.append(cyl_z(1.35, Z_FLOOR - 1, Z_FLOOR + 12, x, y))

    # USB-C socket: its board hangs under the top plate on two M2.5 screws, its front edge against the room-side wall.
    # A rib behind it takes the push of the plug
    z_pcb = USB_Z + USB_SHELL_T / 2 + PCB_T         # back of the board
    for dx in (-1, 1):
        x, y = USB_X + dx * USB_HOLE_X, Y_IN1 - USB_HOLE_Y
        add.append(box(x - 2.5, x + 2.5, y - 2.5, Y_IN1, z_pcb, Z_IN_TOP))
        sub.append(cyl_z(1.05, z_pcb - 1, Z_TOP - 1.2, x, y))
    add.append(box(USB_X - 4, USB_X + 4, Y_IN1 - USB_W - 2.4, Y_IN1 - USB_W - 0.2, z_pcb - PCB_T, Z_IN_TOP))
    sub.append(usb_opening(Y_IN1 - 1, BY1 + 1))

    # XIAO backing wall (board held with foam tape; window for the battery pads on its back)
    add.append(box(XIAO_X - 2.4, XIAO_X, XIAO_Y0 - 0.4, XIAO_Y0 + XIAO_W + 0.4, Z_FLOOR + 3.0, Z_IN_TOP))
    sub.append(box(XIAO_X - 3, XIAO_X + 1, XIAO_Y0 + 3.5, XIAO_Y0 + XIAO_W - 3.5, Z_FLOOR + 2, -16))

    body = fuse(shell, *add)
    # opening in the top plate for roller, arm and motor
    sub.append(box(-26, 18, -19.5, Y_IN1, Z_IN_TOP - 0.5, Z_TOP + 1))
    # panel frame screws (M3 thread-forming) into the window-side wall, through the socket thread blocks
    for sx in (-1, 1):
        sub.append(cyl_y(1.35, BY0 - 1, BY0 + 9.0, sx * (sx0 - 2.0), PANEL_SCREW_Z))
    return cut(body, *sub)


PANEL_SCREW_Z = -22.0


def cover_screw_positions():
    return [(-22, Y_IN0 + 3.0), (22, Y_IN0 + 3.0), (-55, Y_IN1 - 3.0), (55, Y_IN1 - 3.0),
            (-(X_IN - 3.5), 0.0), (X_IN - 3.5, 0.0)]


BUTTON_XY = (50.0, 36.0)
BUTTON_MOUNT_H = 3.0
CUP_SEAT_Z = -22.1          # spring seat height at the nominal preload


def make_cover():
    outer = (cq.Workplane("XY").workplane(offset=Z_FLOOR - COVER_T).center(0, (BY0 + BY1) / 2)
             .rect(2 * BX, BY1 - BY0).extrude(COVER_T).edges("|Z").fillet(3.0)).val()
    # Relieve the raised button mount around the body screw posts without cutting
    # into the cover plate, the screw holes or the button pocket itself.
    button_mount = box(BUTTON_XY[0] - 5, BUTTON_XY[0] + 5, BUTTON_XY[1] - 5, BUTTON_XY[1] + 5,
                       Z_FLOOR, Z_FLOOR + BUTTON_MOUNT_H)
    button_mount = cut(button_mount, *[
        cyl_z(COVER_BOSS_R + COVER_BOSS_CLEARANCE, Z_FLOOR - 1, Z_FLOOR + BUTTON_MOUNT_H + 1, x, y)
        for x, y in cover_screw_positions()
    ])
    add = [
        box(-24.5, -11.5, -11.5, 11.5, Z_FLOOR, Z_FLOOR + 15.0),                      # spring cup guide: holds the cup over 6 mm of preload
        button_mount,
    ]
    sub = []
    for sy in (-1, 1):
        sub.append(cyl_z(4.95, Z_FLOOR + 2.6, Z_FLOOR + 16, SPRING_X, sy * SPRING_Y))  # cup bore
        sub.append(hex_z(5.7, Z_FLOOR - 0.2, Z_FLOOR + 2.7, SPRING_X, sy * SPRING_Y))  # M3 nut trap
        sub.append(cyl_z(1.7, Z_FLOOR - COVER_T - 1, Z_FLOOR + 1, SPRING_X, sy * SPRING_Y))
    for x, y in cover_screw_positions():
        sub.append(cyl_z(1.7, Z_FLOOR - COVER_T - 1, Z_FLOOR + 1, x, y))
    # USB-C of the XIAO (9 x 3.2 mm shell) and the button
    sub.append(box(XIAO_X + 0.9, XIAO_X + 4.9, XIAO_Y0 + XIAO_W / 2 - 4.8, XIAO_Y0 + XIAO_W / 2 + 4.8,
                   Z_FLOOR - COVER_T - 1, Z_FLOOR + 1))
    sub.append(box(BUTTON_XY[0] - 3.15, BUTTON_XY[0] + 3.15, BUTTON_XY[1] - 3.15, BUTTON_XY[1] + 3.15,
                   Z_FLOOR - 0.01, Z_FLOOR + 4))
    sub.append(cyl_z(1.9, Z_FLOOR - COVER_T - 1, Z_FLOOR + 1, *BUTTON_XY))
    return cut(fuse(outer, *add), *sub)


def make_spring_cup():
    """Sits on the preload screw; the spring stands on its flange around the guide pin."""
    return cut(fuse(cyl_z(4.7, 0, 6.0, 0, 0), cyl_z(SPRING_PIN_D / 2, 6.0, 11.0, 0, 0)), cyl_z(1.7, -1, 2.0, 0, 0))


def make_yoke(holes):
    """Local frame: z = 0 at the idler axle, x = 0 at the yoke centre."""
    z_bot = -(max(holes) + LEG_TAIL)
    z_top = BRIDGE_Z0 + BRIDGE_T
    parts, sub = [], []
    for sy in (-1, 1):
        ya, yb = sorted((sy * (LEG_YC - LEG_Y / 2), sy * (LEG_YC + LEG_Y / 2)))
        parts.append(box(-LEG_X / 2, LEG_X / 2, ya, yb, z_bot, z_top))
        parts.append(cq.Solid.makeCone(5.2, 2.5, AXLE_BOSS, V(0, sy * (LEG_YC - LEG_Y / 2), 0), V(0, -sy, 0)))
        for h in holes:
            sub.append(cyl_x(1.7, -LEG_X / 2 - 1, LEG_X / 2 + 1, sy * LEG_YC, -h))
        # lead-in chamfer at the leg tip
        sub.append(prism_y([(-LEG_X / 2 - 0.1, z_bot + 1.5), (-LEG_X / 2 + 1.5, z_bot - 0.1), (-LEG_X / 2 - 0.1, z_bot - 0.1)], ya - 1, yb + 1))
        sub.append(prism_y([(LEG_X / 2 + 0.1, z_bot + 1.5), (LEG_X / 2 - 1.5, z_bot - 0.1), (LEG_X / 2 + 0.1, z_bot - 0.1)], ya - 1, yb + 1))
    parts.append(box(-LEG_X / 2, LEG_X / 2, -(LEG_YC + LEG_Y / 2), LEG_YC + LEG_Y / 2, BRIDGE_Z0, z_top))
    sub.append(cyl_y(1.65, -(LEG_YC + LEG_Y / 2) - 1, LEG_YC + LEG_Y / 2 + 1, 0, 0))   # axle screws
    return cut(fuse(*parts), *sub)


def make_spool():
    """Idler: V-shaped spool on two 623ZZ bearings. Local frame: axis along Y through the origin."""
    half = SPOOL_W / 2
    r_end = IDLER_RW + half * math.tan(ALPHA)
    a = cq.Solid.makeCone(IDLER_RW, r_end, half, V(0, 0, 0), V(0, 1, 0))
    b = cq.Solid.makeCone(IDLER_RW, r_end, half, V(0, 0, 0), V(0, -1, 0))
    sub = [cyl_y(2.0, -half - 1, half + 1, 0, 0),
           cyl_y(BRG_OD / 2 + 0.05, half - BRG_W - 0.2, half + 1, 0, 0),
           cyl_y(BRG_OD / 2 + 0.05, -half - 1, -half + BRG_W + 0.2, 0, 0)]
    return cut(fuse(a, b), *sub)


PANEL_GAP = 4.0             # air gap between body and panel frame


def make_panel_frame(drop=0.0):
    """Tray for the 110 x 60 mm panel on the window-side wall. `drop` lowers the panel (max 20)."""
    drop = max(0.0, min(20.0, drop))
    y_back1 = BY0 - PANEL_GAP
    y_back0 = y_back1 - 1.6
    y_rim0 = y_back0 - (PANEL_T + 0.4)
    hx = PANEL_L / 2 + 0.3 + 2.0
    z1 = Z_TOP - 1.0 - drop
    z0 = z1 - (PANEL_H + 0.6 + 4.0)
    tray = cut(box(-hx, hx, y_rim0, y_back1, z0, z1),
               box(-hx + 2, hx - 2, y_rim0 - 1, y_back0, z0 + 2, z1 - 2),
               cyl_y(2.0, y_back0 - 1, y_back1 + 1, 0, z1 - 12))                      # wire hole
    sx0 = YOKE_X - LEG_X / 2 - FIT
    parts, sub = [tray], []
    for sx in (-1, 1):
        x = sx * (sx0 - 2.0)
        xa, xb = sorted((sx * (hx - 1), sx * (abs(x) + 5)))
        parts.append(box(xa, xb, y_back0, y_back1, PANEL_SCREW_Z - 5, PANEL_SCREW_Z + 5))
        parts.append(cyl_y(4.0, y_back1 - 0.01, BY0, x, PANEL_SCREW_Z))
        sub.append(cyl_y(1.7, y_back0 - 1, BY0 + 1, x, PANEL_SCREW_Z))
    return cut(fuse(*parts), *sub)


# ------------------------------------------------------------------ USB-C
def oval_z(w, t, z0, z1):
    """Flat oval of width w (X) and thickness t (Y), along Z."""
    a = (w - t) / 2
    return fuse(box(-a, a, -t / 2, t / 2, z0, z1), cyl_z(t / 2, z0, z1, -a, 0), cyl_z(t / 2, z0, z1, a, 0))


def z_to_y(shape):
    """Turns +Z to +Y and +Y to -Z."""
    return shape.rotate(V(0, 0, 0), V(1, 0, 0), -90)


def usb_opening(y0, y1):
    """Opening for the plug body in the robot's wall."""
    return z_to_y(oval_z(USB_BODY_W + 2 * USB_GAP, USB_BODY_T + 2 * USB_GAP, y0, y1)).translate(V(USB_X, 0, USB_Z))


def usb_on_board(w, length, mouth):
    """Board with a USB-C socket. Local frame: the plug comes from +Z, the front edge of the board is z = 0, the board lies at -Y."""
    y1 = -USB_SHELL_T / 2
    shell = cut(oval_z(USB_SHELL_W, USB_SHELL_T, mouth - USB_SHELL_L, mouth), oval_z(USB_SHELL_W - 0.6, USB_SHELL_T - 0.6, mouth - USB_SHELL_L + 0.5, mouth + 1))
    return fuse(box(-w / 2, w / 2, y1 - PCB_T, y1, -length, 0), shell)


def usb_plug():
    """Largest plug body that is allowed, with a piece of cable. Local frame: z = 0 on the mouth of the socket."""
    return fuse(oval_z(8.25, 2.4, -6.6, 0.1), oval_z(USB_BODY_W, USB_BODY_T, 0, 20), cyl_z(CABLE_D / 2, 20, 36, 0, 0))


# ------------------------------------------------------------------ battery box
def rounded_box(z0, z1):
    return cq.Workplane("XY").workplane(offset=z0).rect(POD_W, POD_D).extrude(z1 - z0).edges("|Z").fillet(POD_R).val()


def pod_screws():
    return [(s * POD_SCREW_X, -s * POD_SCREW_Y) for s in (-1, 1)]


def make_battery_box():
    """Cell below, charger board above it in two grooves, open at the top. The round rail on its back is as thick as the cable, so the same clips fit both."""
    rail_y, rail_r = -(POD_D / 2 + RAIL_OFF), CABLE_D / 2
    z_cell = POD_FLOOR + POD_CELL_ROOM
    add = [box(-1.2, 1.2, rail_y, -POD_D / 2 + 0.5, 0, POD_H), cyl_z(rail_r, 0, POD_H, 0, rail_y)]
    gap = FABRIC_T + 0.5
    for z in CLIP_ZONES:                    # each clip sits between two collars, so the box cannot slide down; the fabric dips in through the gaps
        for z1 in (z - gap, z + CLIP_W + gap + 2.8):
            add.append(cq.Solid.makeCone(rail_r, rail_r + 2.0, 2.0, V(0, rail_y, z1 - 2.8), V(0, 0, 1)))    # 45 degrees: no support
            add.append(cyl_z(rail_r + 2.0, z1 - 0.8, z1, 0, rail_y))
    shell = cut(rounded_box(0, POD_H), box(-POD_IN_X, POD_IN_X, -POD_IN_Y, POD_IN_Y, z_cell, POD_H + 1),
                cyl_z(POD_BORE / 2, POD_FLOOR, z_cell + 1, 0, 0),
                box(-POD_SIDE_X, POD_SIDE_X, -POD_SIDE_Y, POD_SIDE_Y, POD_FLOOR, z_cell + 1),
                cyl_z(2.0, -1, POD_FLOOR + 1, 0, 0))                                                        # lets gas out, and pushes the cell out
    y_pcb1 = -USB_SHELL_T / 2                                                                               # front of the board
    y_pcb0, reach = y_pcb1 - PCB_T, CHG_L / 2 - CHG_GRIP
    for s in (-1, 1):
        for y0, y1 in ((y_pcb0 - 1.8, y_pcb0 - 0.15), (y_pcb1 + 0.15, y_pcb1 + 1.8)):                       # groove
            xa, xb = sorted((s * reach, s * (POD_IN_X + 0.5)))
            add.append(box(xa, xb, y0, y1, z_cell - 1, POD_H))
        add.append(prism_y([(s * (POD_IN_X + 0.5), CHG_Z), (s * 12.6, CHG_Z), (s * 12.6, CHG_Z - 0.8), (s * reach, CHG_Z - 3.5), (s * (POD_IN_X + 0.5), CHG_Z - 3.5)],
                           y_pcb0 - 1.8, y_pcb1 + 1.8))                                                     # the board stands on this
    sub = []
    for x, y in pod_screws():
        add.append(cyl_z(3.2, z_cell - 1, POD_H, x, y))
        sub.append(cyl_z(1.35, POD_H - 10, POD_H + 1, x, y))
    return cut(fuse(shell, *add), *sub)


def make_battery_cap():
    """Local frame: z = 0 on the rim of the box. It holds the charger board down, so a pull on the plug goes into the two screws."""
    plate = cq.Workplane(obj=rounded_box(0, CAP_T)).faces(">Z").edges().chamfer(0.8).val()
    return cut(plate, oval_z(USB_BODY_W + 2 * USB_GAP, USB_BODY_T + 2 * USB_GAP, -1, CAP_T + 1),
               *[cyl_z(1.7, -1, CAP_T + 1, x, y) for x, y in pod_screws()])


def make_clip():
    """C-clip, pushed from the window side over the fabric and the cable (or the rail). Local frame: cable along Z, open towards +Y."""
    ri = CABLE_D / 2 + FABRIC_T - 0.1       # pinches the fabric by 0.1 mm
    ring = cut(cyl_z(ri + CLIP_T, 0, CLIP_W, 0, 0), cyl_z(ri, -1, CLIP_W + 1, 0, 0))
    a, far = math.pi - CLIP_ARM, 4 * ri
    wedge = cq.Face.makeFromWires(cq.Wire.makePolygon(
        [V(0, 0, -1), V(far * math.sin(a), far * math.cos(a), -1), V(-far * math.sin(a), far * math.cos(a), -1)], close=True))
    rm = ri + CLIP_T / 2
    ends = [cyl_z(CLIP_T / 2, 0, CLIP_W, s * rm * math.sin(a), rm * math.cos(a)) for s in (-1, 1)]
    return fuse(cut(ring, cq.Solid.extrudeLinear(wedge, V(0, 0, CLIP_W + 2))), *ends)


def make_charger_board():
    """Adafruit #6091, standing upright in the battery box."""
    top = CHG_Z + CHG_W
    d, w, z0, z1 = CHG_JST
    y1 = -USB_SHELL_T / 2
    jst = [box(s * d - w / 2, s * d + w / 2, y1 - 0.1, y1 - PCB_T + CHG_T, CHG_Z + z0, CHG_Z + z1) for s in (-1, 1)]
    return fuse(usb_on_board(CHG_L, CHG_W, CHG_MOUTH).translate(V(0, 0, top)), *jst)


def pod_parts():
    """The battery box with everything in it, in its own frame."""
    rail_y, top = -(POD_D / 2 + RAIL_OFF), POD_H + CAP_T
    parts = {
        "battery_box": make_battery_box(), "battery_cap": make_battery_cap().translate(V(0, 0, POD_H)),
        "cell": cyl_z(CELL_D / 2, POD_FLOOR + 0.5, POD_FLOOR + 0.5 + CELL_L, 0, 0),
        "ntc": box(-12.6, -8.0, -1.9, 1.9, 40, 44).cut(cyl_z(CELL_D / 2 + 0.1, 39, 45, 0, 0)),
        "fuse": cyl_z(FUSE_D / 2, 52, 52 + FUSE_L, 12.0, 0),
        "switch": box(10.4, 10.4 + SW_T, -SW_W / 2, SW_W / 2, 30, 30 + SW_L),
        "charger": make_charger_board(),
        "plug_pod": usb_plug().translate(V(0, 0, CHG_Z + CHG_W + CHG_MOUTH + 0.05)),
    }
    for i, z in enumerate(CLIP_ZONES):
        parts[f"clip_{i + 1}"] = make_clip().translate(V(0, rail_y, z))
    for i, (x, y) in enumerate(pod_screws()):
        parts[f"cap_screw_{i + 1}"] = fuse(cyl_z(1.5, top - 12, top, x, y), cyl_z(2.8, top, top + 2, x, y))
    return parts


# ------------------------------------------------------------------ reference solids (bought parts)
def ref_parts():
    y0 = CHEEK_A[1]
    refs = {
        "usb_board": z_to_y(usb_on_board(USB_L, USB_W, 0)).translate(V(USB_X, Y_IN1 - 0.05, USB_Z)),
        "usb_plug": z_to_y(usb_plug()).translate(V(USB_X, Y_IN1, USB_Z)),
        "power_board": box(PWR_X, PWR_X + PWR_L, PWR_Y, PWR_Y + PWR_W, Z_IN_TOP - PWR_T, Z_IN_TOP),
        "xiao": box(XIAO_X, XIAO_X + 4.4, XIAO_Y0, XIAO_Y0 + XIAO_W, Z_FLOOR + 0.2, Z_FLOOR + 0.2 + XIAO_L),
        "driver": box(DRV_X, DRV_X + DRV_L, DRV_Y, DRV_Y + DRV_W, Z_IN_TOP - 3.0, Z_IN_TOP),
        "panel": box(-PANEL_L / 2, PANEL_L / 2, BY0 - PANEL_GAP - 1.6 - PANEL_T, BY0 - PANEL_GAP - 1.6,
                     Z_TOP - 1.0 - 2.3 - PANEL_H, Z_TOP - 1.0 - 2.3),
        "bearing_roller": cut(cyl_y(BRG_OD / 2, CHEEK_B[0], CHEEK_B[0] + BRG_W, 0, 0),
                              cyl_y(BRG_ID / 2, CHEEK_B[0] - 1, CHEEK_B[0] + BRG_W + 1, 0, 0)),
    }
    return refs


def make_springs(rz):
    """Springs as plain cylinders between the cup seat and the arm (for the pictures)."""
    top = -4.5 + rz * (SPRING_X - PIVOT_X) / (-PIVOT_X)
    return [cyl_z(4.5, CUP_SEAT_Z, top, SPRING_X, sy * SPRING_Y) for sy in (-1, 1)]


# ------------------------------------------------------------------ assembly + checks
class Build:
    def __init__(self):
        self.body = make_body()
        self.cover = make_cover()
        self.arm = make_arm()
        self.roller = make_roller()
        self.orings = make_orings()
        self.motor = make_motor()
        self.yoke_s = make_yoke(HOLES_S)
        self.yoke_l = make_yoke(HOLES_L)
        self.spool = make_spool()
        self.cup = make_spring_cup()
        self.panel_frame = make_panel_frame()
        self.pod = pod_parts()
        self.clip = make_clip()
        self.refs = ref_parts()

    def yoke_for(self, d):
        s, l = pick_hole(d, HOLES_S), pick_hole(d, HOLES_L)
        if l:       # the long yoke sits deeper in its sockets: use it whenever it fits
            return "L", self.yoke_l, l
        if s:
            return "S", self.yoke_s, s
        raise ValueError(f"rod {d} mm is outside the 15-40 mm range")

    def placed(self, d, rz=None):
        """All parts in place for a rod of diameter d. rz overrides the roller deflection."""
        size, yoke, (hole, rz_fit) = self.yoke_for(d)
        rz = rz_fit if rz is None else rz
        z_rod = rz + rod_centre_above_roller(d)
        z_axle = z_rod + idler_axle_above_rod(d)
        parts = {
            "body": self.body, "cover": self.cover,
            "arm": place_arm(self.arm, rz), "roller": place_arm(self.roller, rz),
            "motor": place_arm(self.motor, rz),
            "oring_1": place_arm(self.orings[0], rz), "oring_2": place_arm(self.orings[1], rz),
            "bearing_roller": place_arm(self.refs["bearing_roller"], rz),
            "rod": cyl_x(d / 2.0, -130, 130, 0, z_rod),
            "panel_frame": self.panel_frame,
        }
        for i, sx in enumerate((-1, 1)):
            parts[f"yoke_{i + 1}"] = yoke.translate(V(sx * YOKE_X, 0, z_axle))
            parts[f"spool_{i + 1}"] = self.spool.translate(V(sx * YOKE_X, 0, z_axle))
        for i, sy in enumerate((-1, 1)):
            parts[f"cup_{i + 1}"] = self.cup.translate(V(SPRING_X, sy * SPRING_Y, CUP_SEAT_Z - 6.0))
        for i, s in enumerate(make_springs(rz)):
            parts[f"spring_{i + 1}"] = s
        for k in ("usb_board", "usb_plug", "power_board", "xiao", "driver", "panel"):
            parts[k] = self.refs[k]
        info = {"rod": d, "yoke": size, "hole": hole, "roller_deflection": round(rz, 2),
                "rod_centre_z": round(z_rod, 2), "axle_z": round(z_axle, 2),
                "height_above_rod_top": round(z_axle + BRIDGE_Z0 + BRIDGE_T - (z_rod + d / 2.0), 1),
                "rod_bottom_above_body": round(z_rod - d / 2.0 - Z_TOP, 2)}
        return parts, info

    def check(self, d):
        """Interference check for one rod diameter. Returns (rows, ok)."""
        rows, ok = [], True
        parts, info = self.placed(d)

        def clash(a, b, pa=None, pb=None, limit=0.02):
            nonlocal ok
            v = common_volume(pa or parts[a], pb or parts[b])
            good = v <= limit
            ok = ok and good
            rows.append((f"{a} / {b}", f"{v:.3f} mm3", "ok" if good else "CLASH"))

        def touch(a, b, tol=0.05):
            nonlocal ok
            dist = parts[a].distance(parts[b])
            v = common_volume(parts[a], parts[b])
            good = dist <= tol and v <= 1.0
            ok = ok and good
            rows.append((f"{a} touches {b}", f"gap {dist:.3f} mm", "ok" if good else "NO CONTACT"))

        clash("body", "cover")  # catch interference between the cover features and body posts
        # The plate contacts the ends of the posts by design; check radial clearance above it.
        boss_keepouts = [cyl_z(COVER_BOSS_R + COVER_BOSS_CLEARANCE, Z_FLOOR, Z_IN_TOP, x, y)
                         for x, y in cover_screw_positions()]
        clash("cover", "cover screw post clearance", pb=fuse(*boss_keepouts))
        for other in ("body", "cover", "arm", "motor", "yoke_1", "yoke_2", "panel_frame", "roller"):
            clash("rod", other)
        touch("rod", "oring_1")
        touch("rod", "oring_2")
        touch("rod", "spool_1")
        for y in ("yoke_1", "yoke_2"):
            clash(y, "body")
            clash(y, "cover")
        clash("spool_1", "yoke_1")
        clash("spool_1", "body")
        for inner in ("usb_board", "usb_plug", "power_board", "xiao", "driver"):
            clash(inner, "body")
            clash(inner, "cover")
            clash(inner, "arm")
        for other in ("motor", "driver", "xiao"):
            clash("usb_board", other)
            clash("power_board", other)
        clash("usb_board", "usb_plug")
        clash("panel", "panel_frame")
        clash("panel_frame", "body")
        clash("cup_1", "cover")
        # the arm, roller and motor over the whole travel
        for rz in (TRAVEL_DOWN, 0.0, TRAVEL_UP):
            moving = fuse(place_arm(self.arm, rz), place_arm(self.motor, rz), place_arm(self.roller, rz),
                          place_arm(self.orings[0], rz), place_arm(self.orings[1], rz))
            for fixed in ("body", "cover", "usb_board", "power_board", "xiao", "driver"):
                clash(f"arm set at {rz:+.0f}", fixed, pa=moving, pb=parts[fixed])
        return rows, ok, info

    def check_pod(self):
        """Every pair of parts in the battery box, and the room that the clips leave for the fabric. Returns (rows, ok)."""
        rows, ok, p = [], True, self.pod
        names = list(p)
        screwed = {("battery_box", f"cap_screw_{i}") for i in (1, 2)}       # threads cut into the pilot hole
        for i, a in enumerate(names):
            for b in names[i + 1:]:
                if (a, b) in screwed:
                    continue
                v = p[a].intersect(p[b]).Volume()
                ok = ok and v <= 0.02
                rows.append((f"{a} / {b}", f"{v:.3f} mm3", "ok" if v <= 0.02 else "CLASH"))
        rail = cyl_z(CABLE_D / 2, 0, POD_H, 0, -(POD_D / 2 + RAIL_OFF))
        case = rounded_box(0, POD_H)
        for what, gap, low, high in (
                ("clip to rail: fabric pinched by 0.1 mm", p["clip_1"].distance(rail), FABRIC_T - 0.15, FABRIC_T - 0.05),
                ("clip to box: fabric passes", p["clip_1"].distance(case), FABRIC_T + 0.5, 99.0),
                ("cell to box wall", (POD_BORE - CELL_D) / 2, 0.3, 1.0),
                ("charger board up and down between ledge and cap", POD_H - CHG_Z - CHG_W, 0.05, 0.4)):
            good = low <= gap <= high
            ok = ok and good
            rows.append((what, f"{gap:.2f} mm", "ok" if good else "WRONG GAP"))
        for i in (1, 2):
            for way in (-1, 1):
                v = p[f"clip_{i}"].translate(V(0, 0, way * (FABRIC_T + 0.2))).intersect(p["battery_box"]).Volume()
                ok = ok and v <= 0.02
                rows.append((f"clip_{i} to the collar {'below' if way < 0 else 'above'}: fabric passes", f"{v:.3f} mm3", "ok" if v <= 0.02 else "TOO TIGHT"))
        return rows, ok


def export_all(b: Build, rods, drop):
    OUT.mkdir(exist_ok=True)
    flip = lambda s: s.rotate(V(0, 0, 0), V(1, 0, 0), 180)          # top plate on the bed
    on_side = lambda s: s.rotate(V(0, 0, 0), V(0, 1, 0), 90)        # yokes lie flat
    upright = lambda s: s.rotate(V(0, 0, 0), V(1, 0, 0), 90)        # roller / spool axis vertical
    panel = make_panel_frame(drop)
    printable = {
        "body": flip(b.body), "cover": b.cover, "arm": b.arm, "roller": upright(b.roller),
        "yoke_S": on_side(b.yoke_s), "yoke_L": on_side(b.yoke_l), "idler_spool": upright(b.spool),
        "spring_cup": b.cup, "panel_frame": panel.rotate(V(0, 0, 0), V(1, 0, 0), -90),
        "battery_box": b.pod["battery_box"], "battery_cap": flip(b.pod["battery_cap"]), "cable_clip": b.clip,
    }
    summary = {}
    for name, shape in printable.items():
        shape.exportStl(str(OUT / f"{name}.stl"), tolerance=0.03, angularTolerance=0.1)
        shape.exportStep(str(OUT / f"{name}.step"))
        bb = shape.BoundingBox()
        summary[name] = {"volume_cm3": round(shape.Volume() / 1000.0, 1),
                         "size_mm": [round(bb.xlen, 1), round(bb.ylen, 1), round(bb.zlen, 1)]}
    colors = {"body": (0.92, 0.92, 0.90), "cover": (0.80, 0.80, 0.78), "arm": (0.95, 0.60, 0.15),
              "roller": (0.95, 0.60, 0.15), "yoke": (0.92, 0.92, 0.90), "spool": (0.95, 0.60, 0.15),
              "rod": (0.55, 0.57, 0.60), "oring": (0.10, 0.10, 0.10), "motor": (0.75, 0.65, 0.30),
              "cell": (0.20, 0.55, 0.85), "charger": (0.10, 0.45, 0.25), "xiao": (0.10, 0.45, 0.25),
              "driver": (0.10, 0.45, 0.25), "panel": (0.08, 0.10, 0.30), "panel_frame": (0.80, 0.80, 0.78),
              "cup": (0.95, 0.60, 0.15), "spring": (0.70, 0.70, 0.72), "bearing": (0.70, 0.70, 0.72),
              "battery": (0.92, 0.92, 0.90), "clip": (0.95, 0.60, 0.15), "usb_board": (0.10, 0.45, 0.25), "power_board": (0.10, 0.45, 0.25), "switch": (0.75, 0.20, 0.15),
              "usb_plug": (0.15, 0.15, 0.16), "plug": (0.15, 0.15, 0.16), "ntc": (0.10, 0.10, 0.10), "fuse": (0.10, 0.45, 0.25), "cap_screw": (0.70, 0.70, 0.72)}

    def assembly(name, parts):
        assy = cq.Assembly(name=name)
        for part, shape in parts.items():
            key = next((k for k in sorted(colors, key=len, reverse=True) if part.startswith(k)), "body")
            assy.add(shape, name=part, color=cq.Color(*colors[key]))
        return assy

    for d in rods:
        assembly(f"curtain_robot_rod_{d:g}mm", b.placed(d)[0]).save(str(OUT / f"assembly_rod_{d:g}mm.step"))
    assembly("curtain_robot_battery_box", b.pod).save(str(OUT / "assembly_battery_box.step"))
    (OUT / "parts.json").write_text(json.dumps(summary, indent=2))
    return summary


def main():
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("--rod", type=float, action="append", help="extra rod diameter to check and export (mm)")
    ap.add_argument("--panel-drop", type=float, default=0.0, help="lower the solar panel by this much (0-20 mm)")
    ap.add_argument("--cable", type=float, default=CABLE_D, help="outside diameter of the USB-C cable (mm)")
    ap.add_argument("--fabric", type=float, default=FABRIC_T, help="thickness of the curtain fabric (mm)")
    ap.add_argument("--check-only", action="store_true")
    args = ap.parse_args()
    globals().update(CABLE_D=args.cable, FABRIC_T=args.fabric)
    rods = [15.0, 25.0, 40.0] + [r for r in (args.rod or []) if r not in (15.0, 25.0, 40.0)]

    b = Build()
    all_ok, report = True, ["# Fit check\n", "Generated by `cad/curtain_robot.py`. Volumes are overlaps between solids; 0 = no clash.\n"]
    for d in rods:
        rows, ok, info = b.check(d)
        all_ok = all_ok and ok
        print(f"\nrod {d:g} mm: yoke {info['yoke']}, hole {info['hole']:g}, roller pressed {-info['roller_deflection']:+.2f} mm down, "
              f"rod bottom {info['rod_bottom_above_body']} mm above body, top of yoke {info['height_above_rod_top']} mm above rod top "
              f"-> {'OK' if ok else 'FAIL'}")
        bad = [r for r in rows if r[2] != "ok"]
        for r in bad:
            print("   ", *r)
        report.append(f"## Rod {d:g} mm: {'OK' if ok else 'FAIL'}\n")
        report.append(f"- Yoke {info['yoke']}, pin in the hole {info['hole']:g} mm below the idler axle")
        report.append(f"- Roller pressed down {-info['roller_deflection']:.2f} mm from mid travel (travel {TRAVEL_DOWN:g} to +{TRAVEL_UP:g})")
        report.append(f"- Rod bottom {info['rod_bottom_above_body']} mm above the body top; yoke top {info['height_above_rod_top']} mm above the rod top\n")
        report.append("| Pair | Result | |\n|---|---|---|")
        report += [f"| {a} | {v} | {s} |" for a, v, s in rows]
        report.append("")
    rows, ok = b.check_pod()
    all_ok = all_ok and ok
    print(f"\nbattery box -> {'OK' if ok else 'FAIL'}")
    for r in rows:
        if r[2] != "ok":
            print("   ", *r)
    report.append(f"## Battery box: {'OK' if ok else 'FAIL'}\n")
    report.append(f"- Cable {CABLE_D:g} mm, fabric {FABRIC_T:g} mm (`--cable`, `--fabric`)\n")
    report.append("| Pair | Result | |\n|---|---|---|")
    report += [f"| {a} | {v} | {s} |" for a, v, s in rows]
    report.append("")
    # which yoke and hole for every rod size
    report.append("## Yoke and hole by rod diameter\n\n| Rod | Yoke | Hole (mm below idler axle) | Roller pressed down from mid travel | Leg depth in socket |\n|---|---|---|---|---|")
    for d in range(15, 41):
        size, _, (hole, rz) = b.yoke_for(float(d))
        z_axle = rz + rod_centre_above_roller(d) + idler_axle_above_rod(d)
        leg_bottom = z_axle - (max(HOLES_S if size == "S" else HOLES_L) + LEG_TAIL)
        report.append(f"| {d} mm | {size} | {hole:g} | {-rz:+.1f} mm | {Z_TOP - leg_bottom:.0f} mm |")
    report.append("")
    if not args.check_only:
        summary = export_all(b, rods, args.panel_drop)
        report.append("## Printed parts\n\n| Part | Size as exported (mm) | Solid volume |\n|---|---|---|")
        report += [f"| {k} | {v['size_mm'][0]} x {v['size_mm'][1]} x {v['size_mm'][2]} | {v['volume_cm3']} cm3 |" for k, v in summary.items()]
        (HERE / "fit_check.md").write_text("\n".join(report) + "\n")
        print(f"\nexported to {OUT}")
    print("\nFIT CHECK:", "ALL OK" if all_ok else "FAILED")
    raise SystemExit(0 if all_ok else 1)


if __name__ == "__main__":
    main()
