# /// script
# requires-python = ">=3.10"
# dependencies = ["matplotlib"]
# ///
"""Wiring schematic of the solar curtain robot, drawn from one netlist.

    uv run electronics/schematic.py     # writes schematic.svg, schematic.png, wiring.md

The netlist below is the single source: the drawing, the pin table and the checks all come from it.
"""
from __future__ import annotations

from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402
from matplotlib.patches import FancyBboxPatch, Rectangle  # noqa: E402

HERE = Path(__file__).resolve().parent

PARTS = {
    "U1": "Seeed XIAO ESP32C6",
    "U2": "Adafruit bq25185 charger (#6091), in the battery box. Its USB-C socket is the socket of the box",
    "U3": "Pololu DRV8838 driver carrier (#2990)",
    "U4": "One-way switch MAX40200AUK+ on a SOT-23 adapter, in the battery box",
    "U5": "5 V regulator MCP1702-5002E/TO, in the robot",
    "U6": "One-way switch MAX40200AUK+ on a SOT-23 adapter, in the robot",
    "J1": "USB-C socket on a small board, Adafruit #4090, in the robot's room-side wall",
    "W1": "USB-C to USB-C cable, up to 1 m, marked 5 A or 100 W",
    "M1": "Pololu 298:1 HPCB 6 V gearmotor with encoder (#5199), 6-pin JST SH",
    "BT1": "18650 Li-ion pack with protection circuit, in the battery box",
    "F1": "Fuse 3 A, axial (Littelfuse PICO II 0251003), in the plus lead next to the cell",
    "PV1": "Solar panel 6 V 1 W, 110 x 60 mm",
    "RT1": "NTC 6.8 k, B 3977 (Vishay NTCLE100E3682HB0), taped to the cell. Not the usual 10 k",
    "SW1": "Push button (6 x 6 mm tact switch)",
    "R1": "2.2 M", "R2": "2.2 M", "R3": "2.2 M", "R4": "1 M", "R5": "470 k", "R6": "470 k",
    "C1": "10 nF", "C2": "100 nF", "C4": "100 nF", "C3": "47 uF, 16 V or more, low-ESR, polarised (+ to VLINK), at the driver",
    "C5": "1 uF ceramic, at U5", "C6": "1 uF ceramic, at U5 and U6", "C7": "1 uF ceramic, at U4",
}

# net -> list of (part, pin)
NETS = {
    "VPANEL": [("PV1", "+"), ("U5", "VIN"), ("C5", "1"), ("R3", "1")],
    "V5": [("U5", "VOUT"), ("C6", "1"), ("U6", "VDD"), ("R5", "1")],
    "VLINK": [("U6", "OUT"), ("J1", "VBUS"), ("J1", "plug +"), ("W1", "+ robot end"), ("W1", "+ box end"), ("U2", "USB-C +"), ("U2", "D2 pad"),
              ("U4", "OUT"), ("C7", "1"), ("U1", "BAT+ pad"), ("U3", "VM"), ("C3", "+"), ("R1", "1")],
    "VCELL": [("BT1", "+"), ("F1", "1")],
    "VBAT": [("F1", "2"), ("U2", "BATT+")],
    "VSYS": [("U2", "LOAD+"), ("U4", "VDD"), ("U4", "EN")],
    "GND": [("PV1", "-"), ("U5", "GND"), ("U6", "GND"), ("J1", "GND"), ("J1", "plug -"), ("W1", "- robot end"), ("W1", "- box end"), ("U2", "USB-C -"),
            ("BT1", "-"), ("U2", "BATT-"), ("U2", "LOAD-"), ("RT1", "2"), ("U2", "GND pad"), ("U4", "GND"),
            ("U1", "BAT- pad"), ("U1", "GND"), ("U3", "GND"), ("M1", "1 GND"), ("R2", "2"), ("R4", "2"), ("R6", "2"),
            ("C1", "2"), ("C2", "2"), ("C3", "-"), ("SW1", "2"), ("C4", "2"), ("C5", "2"), ("C6", "2"), ("C7", "2")],
    "NTC": [("RT1", "1"), ("U2", "TH")],
    "SUN_EN": [("R5", "2"), ("R6", "1"), ("U6", "EN"), ("U1", "D7 / GPIO17")],
    "VLINK_SENSE": [("R1", "2"), ("R2", "1"), ("C1", "1"), ("U1", "D0 / GPIO0")],
    "VPANEL_SENSE": [("R3", "2"), ("R4", "1"), ("C2", "1"), ("U1", "D2 / GPIO2")],
    "BUTTON": [("SW1", "1"), ("C4", "1"), ("U1", "D1 / GPIO1")],
    "DRV_VCC": [("U1", "D5 / GPIO23"), ("U3", "VCC")],
    "MOT_PHASE": [("U1", "D3 / GPIO21"), ("U3", "PHASE")],
    "MOT_ENABLE": [("U1", "D4 / GPIO22"), ("U3", "ENABLE")],
    "ENC_VCC": [("U1", "D6 / GPIO16"), ("M1", "4 VCC")],
    "ENC_A": [("U1", "D8 / GPIO19"), ("M1", "3 A")],
    "ENC_B": [("U1", "D9 / GPIO20"), ("M1", "2 B")],
    "MOT_M1": [("U3", "OUT1"), ("M1", "6 M1")],
    "MOT_M2": [("U3", "OUT2"), ("M1", "5 M2")],
}

NOT_CONNECTED = {
    "U1": ["5V", "3V3", "D10 / GPIO18"],
    "U2": ["DCIN+ and DCIN-", "S1", "S2", "VS", "IS", "/CE (pulled low on the board: charging allowed)"],
    "U3": ["VIN", "SLEEP (pulled to VCC on the board)"],
    "U4, U6": ["pin 4"],
    "J1": ["D+", "D-", "CC1 and CC2 (their 5.1 k resistors are on the board)", "SBU1", "SBU2"],
}

XIAO_PINS = [
    # pin, gpio, net, direction, what it does
    ("BAT+ pad (back, next to D5)", "-", "VLINK", "power in", "Supply: from the panel in the sun (4.0-5.0 V), else from the battery box (3.1-4.2 V)"),
    ("BAT- pad (back, next to D8)", "-", "GND", "power", "Ground"),
    ("D0", "GPIO0 (ADC1_CH0, LP)", "VLINK_SENSE", "analog in", "Supply voltage / 2. It is the cell's voltage (less about 0.04 V) while the panel is switched off or dark"),
    ("D1", "GPIO1 (LP)", "BUTTON", "in, pull-up, wake", "Button to ground; wakes the board from deep sleep"),
    ("D2", "GPIO2 (ADC1_CH2, LP)", "VPANEL_SENSE", "analog in", "Panel voltage x 0.3125: light level and 'sun present'"),
    ("D3", "GPIO21", "MOT_PHASE", "out", "Motor direction"),
    ("D4", "GPIO22", "MOT_ENABLE", "out, PWM", "Motor speed"),
    ("D5", "GPIO23", "DRV_VCC", "out", "Powers the driver's logic; low = driver fully off"),
    ("D6", "GPIO16", "ENC_VCC", "out", "Powers the encoder; low in sleep"),
    ("D7", "GPIO17", "SUN_EN", "out low, else input", "Low = panel switched off: to read the cell, and while the motor runs. Left open = panel on, also during sleep, reset or a crash"),
    ("D8", "GPIO19", "ENC_A", "in, interrupt", "Encoder channel A"),
    ("D9", "GPIO20", "ENC_B", "in, interrupt", "Encoder channel B"),
    ("GND", "-", "GND", "power", "Ground"),
    ("5V, 3V3, D10", "-", "not connected", "-", "The XIAO's own USB-C stays free for flashing"),
    ("User LED", "GPIO15", "(on board)", "out", "Status blink"),
]


def check():
    seen = {}
    for net, nodes in NETS.items():
        assert len(nodes) >= 2, f"net {net} has one node"
        for node in nodes:
            assert node[0] in PARTS, node
            assert node not in seen, f"{node} is on {seen[node]} and {net}"
            seen[node] = net
    for row in XIAO_PINS:
        if row[2] in NETS:
            assert any(p == "U1" and pin.split(" /")[0].split(" pad")[0] == row[0].split(" pad")[0] for p, pin in NETS[row[2]]), row
    return seen


# ------------------------------------------------------------------ drawing
INK, WIRE, PWR, GNDC, SIG = "#1c1c1c", "#1c1c1c", "#c0392b", "#1c1c1c", "#1f5fa8"


class Sheet:
    def __init__(self):
        self.fig, self.ax = plt.subplots(figsize=(16, 12.6))
        self.ax.set_xlim(0, 200)
        self.ax.set_ylim(-30, 127)
        self.ax.set_aspect("equal")
        self.ax.axis("off")
        self.pins = {}
        self.drawn = set()

    def block(self, ref, x, y, w, h, title, left=(), right=(), top=(), bottom=(), title_below=False):
        self.ax.add_patch(FancyBboxPatch((x, y), w, h, boxstyle="round,pad=0,rounding_size=1.2", fc="#f4f1e8", ec=INK, lw=1.6))
        if not title:
            pass
        elif title_below:
            self.ax.text(x + w / 2, y - 1.2, f"{ref}  {title}", ha="center", va="top", fontsize=10.5, weight="bold", color=INK)
        else:
            self.ax.text(x + w / 2, y + h + 1.2, f"{ref}  {title}", ha="center", va="bottom", fontsize=10.5, weight="bold", color=INK)
        for name, py in left:
            self.pins[(ref, name)] = (x, py, "L")
            self.ax.text(x + 1.0, py, name, ha="left", va="center", fontsize=9, color=INK)
        for name, py in right:
            self.pins[(ref, name)] = (x + w, py, "R")
            self.ax.text(x + w - 1.0, py, name, ha="right", va="center", fontsize=9, color=INK)
        for name, px in top:
            self.pins[(ref, name)] = (px, y + h, "T")
            self.ax.text(px, y + h - 1.0, name, ha="center", va="top", fontsize=9, color=INK)
        for name, px in bottom:
            self.pins[(ref, name)] = (px, y, "B")
            self.ax.text(px, y + 1.0, name, ha="center", va="bottom", fontsize=9, color=INK)

    def wire(self, net, pts, color=SIG, label=None, label_at=None):
        xs, ys = zip(*pts)
        self.ax.plot(xs, ys, color=color, lw=1.7, solid_capstyle="round", zorder=2)
        if label:
            lx, ly = label_at or ((xs[0] + xs[1]) / 2, ys[0])
            self.ax.text(lx, ly + 0.9, label, ha="center", va="bottom", fontsize=8, color=color)

    def connect(self, net, a, b, via=(), color=SIG, label=True, label_at=None):
        """Wire from pin a to pin b through optional corner points."""
        assert a in NETS_OF and NETS_OF[a] == net, (a, net)
        assert b in NETS_OF and NETS_OF[b] == net, (b, net)
        pa, pb = self.pins[a][:2], self.pins[b][:2]
        self.wire(net, [pa, *via, pb], color, net if label is True else label or None, label_at)
        self.drawn.update((a, b))

    def flag(self, net, node, length=5.0, color=None):
        """Short stub with the net name: same name = connected."""
        assert NETS_OF[node] == net, (node, net)
        x, y, side = self.pins[node]
        color = color or (PWR if net.startswith("V") and "SENSE" not in net else GNDC if net == "GND" else SIG)
        if side == "T":
            self.ax.plot([x, x], [y, y + length], color=color, lw=1.7, zorder=2)
            self.tag(net, x, y + length, "up", color)
        else:
            dx = -length if side == "L" else length
            self.ax.plot([x, x + dx], [y, y], color=color, lw=1.7, zorder=2)
            self.tag(net, x + dx, y, "left" if side == "L" else "right", color)
        self.drawn.add(node)

    def tag(self, net, x, y, way, color):
        if net == "GND":
            if way == "up":
                self.ax.plot([x - 1.6, x + 1.6], [y, y], color=color, lw=2.2)
                self.ax.text(x, y + 0.8, "GND", ha="center", va="bottom", fontsize=8, color=color)
            else:
                s = -1 if way == "left" else 1
                self.ax.plot([x, x], [y - 1.6, y + 1.6], color=color, lw=2.2)
                self.ax.text(x + s * 0.9, y, "GND", ha="right" if s < 0 else "left", va="center", fontsize=8, color=color)
            return
        ha = {"left": "right", "right": "left", "up": "center"}[way]
        va = "bottom" if way == "up" else "center"
        off = {"left": (-0.6, 0), "right": (0.6, 0), "up": (0, 0.6)}[way]
        self.ax.text(x + off[0], y + off[1], net, ha=ha, va=va, fontsize=8.5, color=color, weight="bold",
                     bbox=dict(boxstyle="round,pad=0.25", fc="white", ec=color, lw=1.0))

    def spec(self, x, y, text, color="#555555", ha="left", va="center", size=8.5):
        """Voltage, current or other value; not part of the net list."""
        self.ax.text(x, y, text, ha=ha, va=va, fontsize=size, color=color, linespacing=1.35)

    def two_pin(self, ref, x, y, horizontal=True, value=None, plus=False):
        """Small part between (x, y) and 8 units further; returns its two pin positions. plus marks pin 1 as the + side."""
        value = value or PARTS[ref]
        line = lambda xs, ys, lw=1.5: self.ax.plot(xs, ys, color=INK, lw=lw, zorder=3)
        if ref.startswith("C"):  # capacitor: two plates
            if horizontal:
                line([x, x + 3.5], [y, y]); line([x + 4.5, x + 8], [y, y])
                line([x + 3.5] * 2, [y - 1.6, y + 1.6], 2.2); line([x + 4.5] * 2, [y - 1.6, y + 1.6], 2.2)
                if plus:
                    self.ax.text(x + 2.2, y + 1.5, "+", ha="center", va="center", fontsize=11, weight="bold", color=INK)
                self.ax.text(x + 4, y + 2.4, f"{ref} {value}", ha="center", va="bottom", fontsize=7.5)
                return (x, y), (x + 8, y)
            line([x, x], [y, y - 3.5]); line([x, x], [y - 4.5, y - 8])
            line([x - 1.6, x + 1.6], [y - 3.5] * 2, 2.2); line([x - 1.6, x + 1.6], [y - 4.5] * 2, 2.2)
            self.ax.text(x + 2.4, y - 4, f"{ref} {value}", ha="left", va="center", fontsize=8.5)
            return (x, y), (x, y - 8)
        if ref.startswith("SW"):  # push button
            line([x, x + 2], [y, y]); line([x + 6, x + 8], [y, y])
            self.ax.plot([x + 2.2, x + 5.8], [y, y], ls="none", marker="o", ms=4.5, mfc="white", mec=INK, zorder=4)
            line([x + 1.8, x + 6.2], [y + 1.1] * 2, 2.0); line([x + 4] * 2, [y + 1.1, y + 2.1])
            self.ax.text(x + 4, y + 2.4, f"{ref} {value}", ha="center", va="bottom", fontsize=7.5)
            return (x, y), (x + 8, y)
        if horizontal:
            self.ax.add_patch(Rectangle((x + 2, y - 1.2), 4, 2.4, fc="white", ec=INK, lw=1.4, zorder=3))
            if ref.startswith("F"):  # fuse: the wire runs through the box
                line([x + 2, x + 6], [y, y], 1.2)
            self.ax.plot([x, x + 2], [y, y], color=INK, lw=1.5)
            self.ax.plot([x + 6, x + 8], [y, y], color=INK, lw=1.5)
            self.ax.text(x + 4, y + 1.8, f"{ref} {value}", ha="center", va="bottom", fontsize=7.5)
            return (x, y), (x + 8, y)
        self.ax.add_patch(Rectangle((x - 1.2, y - 6), 2.4, 4, fc="white", ec=INK, lw=1.4, zorder=3))
        self.ax.plot([x, x], [y, y - 2], color=INK, lw=1.5)
        self.ax.plot([x, x], [y - 6, y - 8], color=INK, lw=1.5)
        self.ax.text(x + 1.8, y - 4, f"{ref} {value}", ha="left", va="center", fontsize=8.5)
        return (x, y), (x, y - 8)

    def free_tag(self, net, x, y, way):
        color = PWR if net.startswith("V") and "SENSE" not in net else GNDC if net == "GND" else SIG
        self.tag(net, x, y, way, color)

    def dot(self, x, y):
        self.ax.plot([x], [y], marker="o", ms=5, color=INK, zorder=4)


NETS_OF = {}


def draw():
    seen = check()
    NETS_OF.update(seen)
    s = Sheet()
    # blocks
    s.block("PV1", 4, 94, 24, 16, "Solar panel 6 V 1 W", right=[("+", 104), ("-", 98)])
    s.block("U5", 40, 94, 18, 16, "5 V regulator", left=[("VIN", 104), ("GND", 98)], right=[("VOUT", 104)])
    s.block("U6", 72, 94, 18, 16, "One-way switch", left=[("VDD", 104), ("EN", 98)], right=[("OUT", 104), ("GND", 98)])
    s.block("J1", 38, 76, 26, 9, "", right=[("VBUS", 82), ("GND", 78.2)], bottom=[("plug +", 43), ("plug -", 52)])
    s.ax.text(37, 80.5, "J1  USB-C socket\nin the robot (#4090)", ha="right", va="center", fontsize=9.5, weight="bold", color=INK)
    s.ax.add_patch(FancyBboxPatch((1.5, 27.5), 99, 38.8, boxstyle="round,pad=0,rounding_size=1.5", fc="#eef5fb", ec=SIG, lw=1.6, ls=(0, (5, 3)), zorder=0))
    s.ax.text(1.5, 67.2, "BATTERY BOX, on the room side", ha="left", va="bottom", fontsize=9, weight="bold", color=SIG)
    s.block("BT1", 4, 45, 18, 15, "18650 pack", right=[("+", 56), ("-", 49)])
    s.block("RT1", 4, 30, 18, 9, "NTC", right=[("1", 36), ("2", 32)])
    s.block("U2", 36, 29, 32, 34, "", left=[("BATT+", 56), ("BATT-", 49), ("TH", 36), ("GND pad", 32)],
            right=[("LOAD+", 56), ("LOAD-", 49), ("D2 pad", 36)], top=[("USB-C +", 43), ("USB-C -", 52)])
    s.ax.text(52, 53, "U2  Charger\nbq25185 (#6091)", ha="center", va="center", fontsize=9.5, weight="bold", color=INK)
    s.block("U4", 77, 44, 15, 16, "One-way switch", left=[("VDD", 56), ("EN", 49)], right=[("OUT", 56), ("GND", 49)])
    s.block("U1", 112, 38, 36, 76, "XIAO ESP32C6",
            left=[("BAT+ pad", 108), ("BAT- pad", 102), ("D0 / GPIO0", 94), ("D2 / GPIO2", 88),
                  ("D7 / GPIO17", 74), ("D1 / GPIO1", 56), ("GND", 44)],
            right=[("D5 / GPIO23", 108), ("D3 / GPIO21", 102), ("D4 / GPIO22", 96),
                   ("D6 / GPIO16", 76), ("D8 / GPIO19", 70), ("D9 / GPIO20", 64)])
    s.block("U3", 166, 92, 22, 20, "Driver DRV8838", left=[("VCC", 108), ("PHASE", 102), ("ENABLE", 96)],
            right=[("OUT1", 106), ("OUT2", 98)], top=[("VM", 174), ("GND", 182)], title_below=True)
    s.block("M1", 166, 52, 22, 28, "Motor + encoder", left=[("4 VCC", 76), ("3 A", 70), ("2 B", 64), ("1 GND", 58)],
            right=[("6 M1", 74), ("5 M2", 66)], title_below=True)
    # power from the panel
    s.connect("VPANEL", ("PV1", "+"), ("U5", "VIN"), color=PWR)
    s.connect("GND", ("PV1", "-"), ("U5", "GND"), color=GNDC, label=False)
    s.connect("V5", ("U5", "VOUT"), ("U6", "VDD"), color=PWR, label="V5")
    s.flag("SUN_EN", ("U6", "EN"), 2)
    s.flag("GND", ("U6", "GND"), 3)
    s.connect("VLINK", ("U6", "OUT"), ("U1", "BAT+ pad"), via=[(99, 104), (99, 108)], color=PWR, label_at=(103.5, 108))
    s.flag("GND", ("U1", "BAT- pad"), 5)
    s.flag("GND", ("U1", "GND"), 5)
    # the cable: plus and minus from socket to socket
    s.flag("VLINK", ("J1", "VBUS"), 4)
    s.flag("GND", ("J1", "GND"), 4)
    s.ax.add_patch(FancyBboxPatch((40.5, 64.4), 14, 10.4, boxstyle="round,pad=0,rounding_size=1.5", fc="#d9d4c4", ec=INK, lw=1.4, zorder=1))
    s.wire("VLINK", [(43, 63), (43, 76)], PWR)
    s.wire("GND", [(52, 63), (52, 76)], GNDC)
    s.ax.text(47.5, 69.5, "W1\nUSB-C\ncable", ha="center", va="center", fontsize=8.5, weight="bold", color=INK, zorder=4)
    s.drawn.update({("J1", "VBUS"), ("J1", "plug +"), ("J1", "plug -"), ("W1", "+ robot end"), ("W1", "+ box end"), ("W1", "- robot end"), ("W1", "- box end"), ("U2", "USB-C +"), ("U2", "USB-C -")})
    # battery box
    a, b = s.two_pin("F1", 25, 56, value="3 A")
    s.wire("VCELL", [s.pins[("BT1", "+")][:2], a], PWR)
    s.wire("VBAT", [b, s.pins[("U2", "BATT+")][:2]], PWR)
    s.drawn.update({("BT1", "+"), ("F1", "1"), ("F1", "2"), ("U2", "BATT+")})
    s.connect("GND", ("BT1", "-"), ("U2", "BATT-"), color=GNDC, label=False)
    s.connect("NTC", ("RT1", "1"), ("U2", "TH"))
    s.connect("GND", ("RT1", "2"), ("U2", "GND pad"), color=GNDC, label=False)
    s.connect("VSYS", ("U2", "LOAD+"), ("U4", "VDD"), color=PWR)
    s.wire("VSYS", [(75.8, 56), (75.8, 49), (77, 49)], PWR)
    s.dot(75.8, 56)
    s.drawn.add(("U4", "EN"))
    s.flag("GND", ("U2", "LOAD-"), 1)
    s.flag("GND", ("U4", "GND"), 1.2)
    s.connect("VLINK", ("U4", "OUT"), ("U2", "D2 pad"), via=[(98.8, 56), (98.8, 36)], color=PWR, label_at=(84, 36))
    # signals
    s.flag("SUN_EN", ("U1", "D7 / GPIO17"), 4)
    s.flag("VLINK_SENSE", ("U1", "D0 / GPIO0"), 1.5)
    s.flag("VPANEL_SENSE", ("U1", "D2 / GPIO2"), 1.5)
    s.flag("BUTTON", ("U1", "D1 / GPIO1"), 0.8)
    # XIAO <-> driver, encoder
    s.connect("DRV_VCC", ("U1", "D5 / GPIO23"), ("U3", "VCC"), label="DRV_VCC 3.3 V")
    s.connect("MOT_PHASE", ("U1", "D3 / GPIO21"), ("U3", "PHASE"))
    s.connect("MOT_ENABLE", ("U1", "D4 / GPIO22"), ("U3", "ENABLE"))
    s.connect("ENC_VCC", ("U1", "D6 / GPIO16"), ("M1", "4 VCC"), label="ENC_VCC 3.3 V")
    s.connect("ENC_A", ("U1", "D8 / GPIO19"), ("M1", "3 A"))
    s.connect("ENC_B", ("U1", "D9 / GPIO20"), ("M1", "2 B"))
    s.flag("GND", ("M1", "1 GND"), 5)
    s.flag("VLINK", ("U3", "VM"), 3.5)
    s.flag("GND", ("U3", "GND"), 3.5)
    s.connect("MOT_M1", ("U3", "OUT1"), ("M1", "6 M1"), color=PWR, via=[(198, 106), (198, 74)], label_at=(193.5, 106))
    s.connect("MOT_M2", ("U3", "OUT2"), ("M1", "5 M2"), color=PWR, via=[(193, 98), (193, 66)], label_at=(193, 60.5))

    # voltages and currents (sources: docs/calculations.md, bq25185 datasheet, charger board schematic, firmware/src)
    s.spec(5.5, 101, "Rated 6 V, 167 mA\nin full sun\n110 x 60 mm")
    s.spec(5.5, 52.5, "3.0 V empty\n4.2 V full\n2200 mAh")
    s.spec(5.2, 34, "6.8 k, B 3977\n25 C: 0.26 V\n45 C: 0.11 V", size=7.5)
    s.spec(34, 103.2, "4-6 V", PWR, "center", "top")
    s.spec(65, 103.2, "4-5 V", PWR, "center", "top")
    s.spec(105.5, 107.2, "3.1-5 V", PWR, "center", "top")
    s.spec(56.5, 70.3, "up to 1 m, marked 5 A\nSun: 4-5 V to the box, up to 167 mA\nNo sun: 3-4.2 V to the robot", ha="left", size=8.5)
    s.spec(71.7, 55.2, "3-4.5 V", PWR, "center", "top", size=7.5)
    s.spec(52, 44, "charges to 4.2 V, max 0.5 A,\nnot above 45 C in the cell;\ncuts the cell off at 3.0 V", ha="center", size=7.5)
    s.spec(146.5, 50, "Logic 3.3 V\nWhole robot asleep:\n63 uA (datasheets)\nRadio: about 80 mA\n(estimate), peaks\nup to 354 mA", ha="right")
    s.spec(110, 70.5, "low = panel off,\nopen = on (2.5 V)", SIG, "right", "center", size=8)
    s.spec(157, 95.2, "PWM 20 kHz", SIG, "center", "top")
    s.spec(176, 86.6, "VM 0-11 V, max 1.7 A", ha="center")
    s.spec(177, 46.4, "298:1, up to 3.6 V average\nMoving: about 0.4 A\nStalled: about 0.9 A\n(estimates)", ha="center", va="top")
    s.spec(177, 70, "encoder", ha="center")

    # dividers and small parts (bottom rows), joined by net names
    def divider(x, y, top_net, mid_net, r_top, r_bot, cap=None):
        s.free_tag(top_net, x, y, "left")
        a, b = s.two_pin(r_top, x, y)
        s.ax.plot([b[0], b[0] + 2], [y, y], color=INK, lw=1.5)
        c, d = s.two_pin(r_bot, b[0] + 2, y)
        s.dot(*b)
        s.free_tag("GND", d[0] + 1.5, y, "right")
        s.ax.plot([d[0], d[0] + 1.5], [y, y], color=INK, lw=1.5)
        s.ax.plot([b[0], b[0]], [y, y + 6], color=SIG, lw=1.7)
        s.free_tag(mid_net, b[0], y + 6, "up")
        if cap:
            e, f = s.two_pin(cap, b[0], y, horizontal=False)
            s.free_tag("GND", f[0], f[1] - 0.2, "right")
        for part, pins in ((r_top, ("1", "2")), (r_bot, ("1", "2")), (cap, ("1", "2"))):
            s.drawn.update((part, p) for p in pins if part)

    def cap(ref, x, y, net, value, plus=False):
        s.free_tag(net, x, y, "left")
        a, b = s.two_pin(ref, x, y, value=value, plus=plus)
        s.ax.plot([b[0], b[0] + 1.5], [y, y], color=INK, lw=1.5)
        s.free_tag("GND", b[0] + 1.5, y, "right")
        s.drawn.update({(ref, "+" if plus else "1"), (ref, "-" if plus else "2")})

    divider(14, 12, "VLINK", "VLINK_SENSE", "R1", "R2", "C1")
    divider(68, 12, "VPANEL", "VPANEL_SENSE", "R3", "R4", "C2")
    divider(122, 12, "V5", "SUN_EN", "R5", "R6")
    s.spec(31, 19.5, "half the supply:\n1.5-2.5 V", SIG)
    s.spec(86, 19.5, "panel voltage / 3.2:\n1.3-1.9 V in the sun", SIG)
    s.spec(138, 19.5, "keeps the panel on\nwhen D7 is open", SIG)
    s.spec(180, 18.5, "3.3 V, pressed = 0 V", SIG, "center")
    # button
    s.free_tag("BUTTON", 174.5, 12, "left")
    s.ax.plot([174.5, 176], [12, 12], color=INK, lw=1.5)
    a, b = s.two_pin("SW1", 176, 12, value="button")
    s.ax.plot([b[0], b[0] + 1.5], [12, 12], color=INK, lw=1.5)
    s.free_tag("GND", b[0] + 1.5, 12, "right")
    s.dot(*a)
    e, f = s.two_pin("C4", a[0], 12, horizontal=False)
    s.free_tag("GND", f[0], f[1] - 0.2, "right")
    s.drawn.update({("SW1", "1"), ("SW1", "2"), ("C4", "1"), ("C4", "2")})
    cap("C5", 14, -9, "VPANEL", "1 uF, at U5")
    cap("C6", 50, -9, "V5", "1 uF, at U5 and U6")
    cap("C7", 86, -9, "VLINK", "1 uF, at U4 in the box")
    cap("C3", 126, -9, "VLINK", "47 uF, at the driver", plus=True)

    s.ax.text(4, 126, "Solar curtain robot: wiring", ha="left", va="top", fontsize=15, weight="bold", color=INK)
    s.ax.plot([100, 105], [124.5, 124.5], color=PWR, lw=2.4); s.spec(106, 124.5, "power", INK, size=9.5)
    s.ax.plot([117, 122], [124.5, 124.5], color=SIG, lw=2.4); s.spec(123, 124.5, "signal, 3.3 V logic", INK, size=9.5)
    s.ax.plot([147, 152], [124.5, 124.5], color=GNDC, lw=2.4); s.spec(153, 124.5, "ground. Same net name = same wire", INK, size=9.5)
    notes = ("Charger board changes: remove the green PWR LED and the orange CHG LED, cut the TH jumper (the NTC goes on TH). \"D2 pad\" = the end of diode D2 without the stripe.\n"
             "XIAO battery pads (back): minus is next to D8, plus is next to D5. C3 is polarised: plus to VLINK. Pins of U4 and U6: 1 VDD, 2 GND, 3 EN, 5 OUT. U5: 1 GND, 2 VIN, 3 VOUT.\n"
             "A phone charger may go into the box: it meets the charger, never the bare cell.  Design v3: see Known issues in the README before building.")
    s.spec(100, -24, notes, INK, "center", size=9.5)

    missing = [n for n in seen if n not in s.drawn]
    assert not missing, f"not drawn: {missing}"
    s.fig.savefig(HERE / "schematic.svg", bbox_inches="tight", pad_inches=0.2, metadata={"Date": None})
    s.fig.savefig(HERE / "schematic.png", dpi=200, bbox_inches="tight", pad_inches=0.2, facecolor="white")
    plt.close(s.fig)


def write_tables():
    out = ["# Wiring\n", "Generated by `electronics/schematic.py`. Drawing: `schematic.png` / `schematic.svg`.\n",
           "## XIAO ESP32C6 pin table\n", "| XIAO pin | Chip pin | Net | Direction | Use |", "|---|---|---|---|---|"]
    out += [f"| {a} | {b} | {c} | {d} | {e} |" for a, b, c, d, e in XIAO_PINS]
    out += ["", "## Net list\n", "| Net | Connects |", "|---|---|"]
    for net, nodes in NETS.items():
        out.append(f"| {net} | " + ", ".join(f"{p} {pin}" for p, pin in nodes) + " |")
    out += ["", "## USB-C cable\n",
            "Any USB-C to USB-C cable marked 5 A or 100 W, up to 1 m. Only plus (VBUS) and minus (GND) are used, so it fits either way round.",
            "",
            "- In the sun the robot feeds the cable with up to 5.0 V, and the charger in the box charges the cell from it.",
            "- Without sun the box feeds the cable with the cell's voltage, 3.0-4.2 V.",
            "- U4 and U6 let current through in one direction only, so the two sources never push into each other.",
            "- The box takes a USB charger too, because its socket is the input of its own charger. A charger with a USB-A socket and an A-to-C cable always works.",
            "  A charger with a USB-C socket may refuse: it only starts when it finds no voltage on the cable, and the box puts the cell's voltage there."]
    out += ["", "## Not connected\n"]
    out += [f"- {ref}: {', '.join(pins)}" for ref, pins in NOT_CONNECTED.items()]
    out += ["", "## Parts on the schematic\n", "| Ref | Part |", "|---|---|"]
    out += [f"| {ref} | {desc} |" for ref, desc in PARTS.items()]
    (HERE / "wiring.md").write_text("\n".join(out) + "\n")


if __name__ == "__main__":
    draw()
    write_tables()
    print("wrote schematic.svg, schematic.png, wiring.md")
