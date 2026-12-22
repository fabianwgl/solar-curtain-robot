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
    "U2": "Adafruit bq25185 charger (#6091)",
    "U3": "Pololu DRV8838 driver carrier (#2990)",
    "M1": "Pololu 298:1 HPCB 6 V gearmotor with encoder (#5199), 6-pin JST SH",
    "BT1": "18650 Li-ion pack with protection circuit, in the battery box",
    "F1": "Fuse 3 A, axial (Littelfuse PICO II 0251003), in the plus lead next to the cell",
    "J1": "Plug XT30(2+2): female half on the battery box, male half on the cable",
    "PV1": "Solar panel 6 V 1 W, 110 x 60 mm",
    "RT1": "NTC 10 k, B 3435, taped to the cell",
    "SW1": "Push button (6 x 6 mm tact switch)",
    "R1": "2.2 M", "R2": "2.2 M", "R3": "2.2 M", "R4": "1 M", "R5": "10 k",
    "C1": "100 nF", "C2": "100 nF", "C4": "100 nF", "C3": "47 uF, 16 V or more, low-ESR, polarised (+ to VSYS), at the driver",
}

# net -> list of (part, pin)
NETS = {
    "VPANEL": [("PV1", "+"), ("U2", "DCIN+"), ("R3", "1")],
    "VCELL": [("BT1", "+"), ("F1", "1")],
    "VBAT": [("F1", "2"), ("J1", "+"), ("U2", "BATT+"), ("U2", "BATT pad"), ("R1", "1")],
    "VSYS": [("U2", "LOAD+"), ("U1", "BAT+ pad"), ("U3", "VM"), ("C3", "+")],
    "GND": [("PV1", "-"), ("U2", "DCIN-"), ("BT1", "-"), ("J1", "-"), ("U2", "BATT-"), ("U2", "LOAD-"),
            ("RT1", "2"), ("J1", "2"), ("U2", "GND pad"), ("U1", "BAT- pad"), ("U1", "GND"), ("U3", "GND"), ("M1", "1 GND"), ("R2", "2"),
            ("R4", "2"), ("C1", "2"), ("C2", "2"), ("C3", "-"), ("SW1", "2"), ("C4", "2")],
    "NTC": [("RT1", "1"), ("J1", "1"), ("U2", "TH"), ("R5", "1")],
    "NTC_ADC": [("R5", "2"), ("U1", "GPIO4 pad")],
    "VBAT_SENSE": [("R1", "2"), ("R2", "1"), ("C1", "1"), ("U1", "D0 / GPIO0")],
    "VPANEL_SENSE": [("R3", "2"), ("R4", "1"), ("C2", "1"), ("U1", "D2 / GPIO2")],
    "BUTTON": [("SW1", "1"), ("C4", "1"), ("U1", "D1 / GPIO1")],
    "CHG_CE": [("U2", "/CE"), ("U1", "D7 / GPIO17")],
    "CHG_STAT": [("U2", "S2"), ("U1", "D10 / GPIO18")],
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
    "U1": ["5V", "3V3"],
    "U2": ["S1", "VS", "IS", "USB-C (not reachable in the body)"],
    "U3": ["VIN", "SLEEP (pulled to VCC on the board)"],
}

XIAO_PINS = [
    # pin, gpio, net, direction, what it does
    ("BAT+ pad (back, next to D5)", "-", "VSYS", "power in", "Supply from the charger's LOAD output (3.0-4.5 V)"),
    ("BAT- pad (back, next to D8)", "-", "GND", "power", "Ground"),
    ("D0", "GPIO0 (ADC1_CH0, LP)", "VBAT_SENSE", "analog in", "Cell voltage / 2"),
    ("D1", "GPIO1 (LP)", "BUTTON", "in, pull-up, wake", "Button to ground; wakes the board from deep sleep"),
    ("D2", "GPIO2 (ADC1_CH2, LP)", "VPANEL_SENSE", "analog in", "Panel voltage x 0.3125: light level and 'sun present'"),
    ("D3", "GPIO21", "MOT_PHASE", "out", "Motor direction"),
    ("D4", "GPIO22", "MOT_ENABLE", "out, PWM", "Motor speed"),
    ("D5", "GPIO23", "DRV_VCC", "out", "Powers the driver's logic; low = driver fully off"),
    ("D6", "GPIO16", "ENC_VCC", "out", "Powers the encoder; low in sleep"),
    ("D7", "GPIO17", "CHG_CE", "out", "High = stop charging (too hot or too cold)"),
    ("D8", "GPIO19", "ENC_A", "in, interrupt", "Encoder channel A"),
    ("D9", "GPIO20", "ENC_B", "in, interrupt", "Encoder channel B"),
    ("D10", "GPIO18", "CHG_STAT", "in", "Low while charging, and also after a latched fault or the expired 6 h timer (charger S2)"),
    ("GPIO4 pad (back, MTMS)", "GPIO4 (ADC1_CH4)", "NTC_ADC", "analog in",
     "Cell temperature: the charger feeds 38 uA through the NTC while the panel powers it. R5 protects the pin if a pinched cable joins the NTC wire and the battery"),
    ("GND", "-", "GND", "power", "Ground"),
    ("5V, 3V3", "-", "not connected", "-", "USB-C stays free for flashing and slow charging"),
    ("User LED", "GPIO15", "(on board)", "out", "Status blink"),
]


# the four cores of the battery cable: core, size, in the battery box, plug J1, in the robot
CABLE = [
    ("Thick, plus", "0.5 mm2 (20 AWG)", "cell plus, through the fuse F1", "+", "charger BATT plug, plus"),
    ("Thick, minus", "0.5 mm2 (20 AWG)", "cell minus", "-", "charger BATT plug, minus"),
    ("Thin 1", "28 AWG or thicker", "NTC", "1", "charger TH pad"),
    ("Thin 2", "28 AWG or thicker", "NTC, other leg", "2", "a GND pad of the charger, on its own: not together with the thick minus"),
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
        self.fig, self.ax = plt.subplots(figsize=(16, 10.4))
        self.ax.set_xlim(0, 200)
        self.ax.set_ylim(-3, 127)
        self.ax.set_aspect("equal")
        self.ax.axis("off")
        self.pins = {}
        self.far = {}
        self.drawn = set()

    def block(self, ref, x, y, w, h, title, left=(), right=(), top=(), title_below=False):
        self.ax.add_patch(FancyBboxPatch((x, y), w, h, boxstyle="round,pad=0,rounding_size=1.2", fc="#f4f1e8", ec=INK, lw=1.6))
        if title_below:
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

    def wire(self, net, pts, color=SIG, label=None, label_at=None):
        xs, ys = zip(*pts)
        self.ax.plot(xs, ys, color=color, lw=1.7, solid_capstyle="round", zorder=2)
        if label:
            lx, ly = label_at or ((xs[0] + xs[1]) / 2, ys[0])
            self.ax.text(lx, ly + 0.9, label, ha="center", va="bottom", fontsize=8, color=color)

    def plug(self, ref, x, y0, y1, pins, title):
        """Plug with two halves: wires arrive on the left at pins[], leave on the right at far[]."""
        for dx in (0, 2.1):
            self.ax.add_patch(FancyBboxPatch((x + dx, y0), 1.9, y1 - y0, boxstyle="round,pad=0,rounding_size=0.5", fc="#d9d4c4", ec=INK, lw=1.4, zorder=3))
        self.ax.text(x + 2, y1 + 1.0, f"{ref}  {title}", ha="center", va="bottom", fontsize=9.5, weight="bold", color=INK,
                     bbox=dict(boxstyle="round,pad=0.1", fc="white", ec="none"), zorder=3)
        for name, py in pins:
            self.pins[(ref, name)] = (x, py, "L")
            self.far[(ref, name)] = (x + 4, py)

    def connect(self, net, a, b, via=(), color=SIG, label=True, label_at=None):
        """Wire from pin a (of a plug: from its far side) to pin b through optional corner points."""
        assert a in NETS_OF and NETS_OF[a] == net, (a, net)
        assert b in NETS_OF and NETS_OF[b] == net, (b, net)
        pa, pb = self.far.get(a, self.pins[a][:2]), self.pins[b][:2]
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
    s.block("PV1", 4, 94, 26, 16, "Solar panel 6 V 1 W", right=[("+", 104), ("-", 98)])
    s.ax.add_patch(FancyBboxPatch((1.5, 34.5), 36.5, 52, boxstyle="round,pad=0,rounding_size=1.5", fc="#eef5fb", ec=SIG, lw=1.6, ls=(0, (5, 3)), zorder=0))
    s.ax.text(1.5, 87.4, "BATTERY BOX, room side of the curtain", ha="left", va="bottom", fontsize=9, weight="bold", color=SIG)
    s.block("BT1", 4, 64, 18, 16, "18650 pack", right=[("+", 76), ("-", 68)])
    s.block("RT1", 4, 41, 18, 11, "NTC", right=[("1", 48), ("2", 44)])
    s.plug("J1", 36, 41, 79, [("+", 76), ("-", 68), ("1", 48), ("2", 44)], "plug")
    s.block("U2", 52, 38, 34, 72, "Charger bq25185 (#6091)",
            left=[("DCIN+", 104), ("DCIN-", 98), ("BATT+", 76), ("BATT-", 68), ("TH", 48), ("GND pad", 44)],
            right=[("LOAD+", 104), ("LOAD-", 98), ("BATT pad", 82), ("/CE", 74), ("S2", 68)])
    s.block("U1", 112, 38, 36, 76, "XIAO ESP32C6",
            left=[("BAT+ pad", 108), ("BAT- pad", 102), ("D0 / GPIO0", 94), ("D2 / GPIO2", 88),
                  ("D7 / GPIO17", 74), ("D10 / GPIO18", 68), ("D1 / GPIO1", 56), ("GPIO4 pad", 50), ("GND", 44)],
            right=[("D5 / GPIO23", 108), ("D3 / GPIO21", 102), ("D4 / GPIO22", 96),
                   ("D6 / GPIO16", 76), ("D8 / GPIO19", 70), ("D9 / GPIO20", 64)])
    s.block("U3", 166, 92, 22, 20, "Driver DRV8838", left=[("VCC", 108), ("PHASE", 102), ("ENABLE", 96)],
            right=[("OUT1", 106), ("OUT2", 98)], top=[("VM", 174), ("GND", 182)], title_below=True)
    s.block("M1", 166, 52, 22, 28, "Motor + encoder", left=[("4 VCC", 76), ("3 A", 70), ("2 B", 64), ("1 GND", 58)],
            right=[("6 M1", 74), ("5 M2", 66)], title_below=True)
    # power
    s.connect("VPANEL", ("PV1", "+"), ("U2", "DCIN+"), color=PWR)
    s.connect("GND", ("PV1", "-"), ("U2", "DCIN-"), color=GNDC, label=False)
    a, b = s.two_pin("F1", 25, 76, value="3 A")
    s.wire("VCELL", [s.pins[("BT1", "+")][:2], a], PWR)
    s.wire("VBAT", [b, s.pins[("J1", "+")][:2]], PWR)
    s.drawn.update({("BT1", "+"), ("F1", "1"), ("F1", "2")})
    s.connect("GND", ("BT1", "-"), ("J1", "-"), color=GNDC, label=False)
    s.connect("NTC", ("RT1", "1"), ("J1", "1"), label=False)
    s.connect("GND", ("RT1", "2"), ("J1", "2"), color=GNDC, label=False)
    # the cable
    s.ax.add_patch(FancyBboxPatch((41, 41), 10, 39, boxstyle="round,pad=0,rounding_size=1.5", fc="#ececec", ec="none", zorder=0))
    s.connect("VBAT", ("J1", "+"), ("U2", "BATT+"), color=PWR)
    s.connect("GND", ("J1", "-"), ("U2", "BATT-"), color=GNDC, label=False)
    s.connect("NTC", ("J1", "1"), ("U2", "TH"))
    s.connect("GND", ("J1", "2"), ("U2", "GND pad"), color=GNDC, label=False)
    s.connect("VSYS", ("U2", "LOAD+"), ("U1", "BAT+ pad"), via=[(98, 104), (98, 108)], color=PWR, label_at=(92, 104))
    s.flag("GND", ("U2", "LOAD-"), 5)
    s.flag("GND", ("U1", "BAT- pad"), 5)
    s.flag("VBAT", ("U2", "BATT pad"), 5)
    s.flag("GND", ("U1", "GND"), 5)
    # signals charger <-> XIAO
    s.connect("CHG_CE", ("U2", "/CE"), ("U1", "D7 / GPIO17"), label="CHG_CE: 3.3 V = stop")
    s.connect("CHG_STAT", ("U2", "S2"), ("U1", "D10 / GPIO18"), label="CHG_STAT")
    s.flag("VBAT_SENSE", ("U1", "D0 / GPIO0"), 4)
    s.flag("VPANEL_SENSE", ("U1", "D2 / GPIO2"), 4)
    s.flag("BUTTON", ("U1", "D1 / GPIO1"), 4)
    a, b = s.two_pin("R5", 95, 50)
    s.free_tag("NTC", 94, 50, "left")
    s.wire("NTC", [(94, 50), a])
    s.wire("NTC_ADC", [b, s.pins[("U1", "GPIO4 pad")][:2]], label="NTC_ADC", label_at=(107.5, 50))
    s.drawn.update({("R5", "1"), ("R5", "2"), ("U1", "GPIO4 pad")})
    # XIAO <-> driver, encoder
    s.connect("DRV_VCC", ("U1", "D5 / GPIO23"), ("U3", "VCC"), label="DRV_VCC 3.3 V")
    s.connect("MOT_PHASE", ("U1", "D3 / GPIO21"), ("U3", "PHASE"))
    s.connect("MOT_ENABLE", ("U1", "D4 / GPIO22"), ("U3", "ENABLE"))
    s.connect("ENC_VCC", ("U1", "D6 / GPIO16"), ("M1", "4 VCC"), label="ENC_VCC 3.3 V")
    s.connect("ENC_A", ("U1", "D8 / GPIO19"), ("M1", "3 A"))
    s.connect("ENC_B", ("U1", "D9 / GPIO20"), ("M1", "2 B"))
    s.flag("GND", ("M1", "1 GND"), 5)
    s.flag("VSYS", ("U3", "VM"), 3.5)
    s.flag("GND", ("U3", "GND"), 3.5)
    s.connect("MOT_M1", ("U3", "OUT1"), ("M1", "6 M1"), color=PWR, via=[(198, 106), (198, 74)], label_at=(193.5, 106))
    s.connect("MOT_M2", ("U3", "OUT2"), ("M1", "5 M2"), color=PWR, via=[(193, 98), (193, 66)], label_at=(193, 60.5))

    # voltages and currents (sources: docs/calculations.md, bq25185 datasheet, charger board schematic, firmware/src)
    s.spec(5.5, 102, "Rated 6 V, 167 mA\nin full sun\n110 x 60 mm")
    s.spec(5.5, 72, "3.0 V empty\n4.2 V full\n2200 mAh")
    s.spec(5.5, 46.5, "10 k, B 3435\non the cell", size=8)
    s.spec(4, 37.6, "25 C: 10 k, 0.38 V\n45 C: 4.8 k, 0.18 V", size=8)
    s.spec(46, 58, "cable\nup to\n1 m", INK, "center")
    s.spec(41, 103.2, "4-5 V charging", PWR, "center", "top")
    s.spec(46, 75.2, "3.0-4.2 V", PWR, "center", "top", size=8)
    s.spec(105, 107.2, "3.0-4.5 V", PWR, "center", "top")
    s.spec(84.5, 53, "Use a 6 V panel only\nLOAD: up to 4.5 V in sun,\nelse the cell's voltage\nCharges to 4.2 V, max 0.5 A\nCuts the cell off at 3.0 V\nTH: 38 uA through the NTC", ha="right")
    s.spec(146.5, 50, "Logic 3.3 V\nWhole robot asleep:\n24 uA (datasheets)\nRadio: about 80 mA\n(estimate), peaks\nup to 354 mA", ha="right")
    s.spec(99, 67.2, "0 V = charging or fault", SIG, "center", "top", size=8)
    s.spec(157, 95.2, "PWM 20 kHz", SIG, "center", "top")
    s.spec(176, 86.6, "VM 0-11 V, max 1.7 A", ha="center")
    s.spec(177, 46.4, "298:1, up to 3.6 V average\nMoving: about 0.4 A\nStalled: about 1 A\n(estimates)", ha="center", va="top")
    s.spec(177, 70, "encoder", ha="center")

    # dividers and small parts (bottom row), joined by net names
    def divider(x, top_net, mid_net, r_top, r_bot, cap):
        y = 20
        s.free_tag(top_net, x, y, "left")
        a, b = s.two_pin(r_top, x, y)
        s.ax.plot([b[0], b[0] + 2], [y, y], color=INK, lw=1.5)
        c, d = s.two_pin(r_bot, b[0] + 2, y)
        s.dot(*b)
        s.free_tag("GND", d[0] + 1.5, y, "right")
        s.ax.plot([d[0], d[0] + 1.5], [y, y], color=INK, lw=1.5)
        s.ax.plot([b[0], b[0]], [y, y + 6], color=SIG, lw=1.7)
        s.free_tag(mid_net, b[0], y + 6, "up")
        e, f = s.two_pin(cap, b[0], y, horizontal=False)
        s.free_tag("GND", f[0], f[1] - 0.2, "right")
        for part, pins in ((r_top, ("1", "2")), (r_bot, ("1", "2")), (cap, ("1", "2"))):
            s.drawn.update((part, p) for p in pins)

    divider(14, "VBAT", "VBAT_SENSE", "R1", "R2", "C1")
    divider(70, "VPANEL", "VPANEL_SENSE", "R3", "R4", "C2")
    s.spec(30, 27, "half the cell voltage:\n1.5-2.1 V", SIG)
    s.spec(87.5, 27, "panel voltage / 3.2:\n1.2-1.6 V charging", SIG)
    s.spec(132, 26.5, "3.3 V, pressed = 0 V", SIG, "center")
    # button
    s.free_tag("BUTTON", 126.5, 20, "left")
    s.ax.plot([126.5, 128], [20, 20], color=INK, lw=1.5)
    a, b = s.two_pin("SW1", 128, 20, value="button")
    s.ax.plot([b[0], b[0] + 1.5], [20, 20], color=INK, lw=1.5)
    s.free_tag("GND", b[0] + 1.5, 20, "right")
    s.dot(*a)
    e, f = s.two_pin("C4", a[0], 20, horizontal=False)
    s.free_tag("GND", f[0], f[1] - 0.2, "right")
    s.drawn.update({("SW1", "1"), ("SW1", "2"), ("C4", "1"), ("C4", "2")})
    # bulk capacitor
    s.free_tag("VSYS", 160, 20, "left")
    a, b = s.two_pin("C3", 160, 20, value="47 uF, at the driver", plus=True)
    s.ax.plot([b[0], b[0] + 1.5], [20, 20], color=INK, lw=1.5)
    s.free_tag("GND", b[0] + 1.5, 20, "right")
    s.drawn.update({("C3", "+"), ("C3", "-")})

    s.ax.text(4, 126, "Solar curtain robot: wiring", ha="left", va="top", fontsize=15, weight="bold", color=INK)
    s.ax.plot([100, 105], [124.5, 124.5], color=PWR, lw=2.4); s.spec(106, 124.5, "power", INK, size=9.5)
    s.ax.plot([117, 122], [124.5, 124.5], color=SIG, lw=2.4); s.spec(123, 124.5, "signal, 3.3 V logic", INK, size=9.5)
    s.ax.plot([147, 152], [124.5, 124.5], color=GNDC, lw=2.4); s.spec(153, 124.5, "ground. Same net name = same wire", INK, size=9.5)
    notes = ("Charger board changes: remove the green PWR LED, cut the TH jumper (the NTC goes on TH). The NTC has its own ground wire to a GND pad of that board.\n"
             "XIAO battery pads (back): minus is next to D8, plus is next to D5. C3 is polarised: plus to VSYS.\n"
             "Not connected: U1 5V and 3V3; U2 S1, VS, IS; U3 VIN and SLEEP.  Design v2: see Known issues in the README before building.")
    s.spec(100, 0.5, notes, INK, "center", size=9.5)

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
    out += ["", "## Battery cable (up to 1 m)\n", "| Core | Size | In the battery box | Plug J1 | In the robot |", "|---|---|---|---|---|"]
    out += [f"| {a} | {b} | {c} | {d} | {e} |" for a, b, c, d, e in CABLE]
    out += ["", "The charger's BATT plug is a JST-PH and takes thin leads only: solder a short PH lead (up to 10 cm) to the thick cores inside the robot.",
            "Never leave a USB plug on a battery cable: someone could push it into a charger."]
    out += ["", "## Not connected\n"]
    out += [f"- {ref}: {', '.join(pins)}" for ref, pins in NOT_CONNECTED.items()]
    out += ["", "## Parts on the schematic\n", "| Ref | Part |", "|---|---|"]
    out += [f"| {ref} | {desc} |" for ref, desc in PARTS.items()]
    (HERE / "wiring.md").write_text("\n".join(out) + "\n")


if __name__ == "__main__":
    draw()
    write_tables()
    print("wrote schematic.svg, schematic.png, wiring.md")
