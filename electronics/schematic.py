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
    "BT1": "18650 Li-ion pack with protection circuit, JST-PH",
    "PV1": "Solar panel 6 V 1 W, 110 x 60 mm",
    "RT1": "NTC 10 k, B 3435, taped to the cell",
    "SW1": "Push button (6 x 6 mm tact switch)",
    "R1": "2.2 M", "R2": "2.2 M", "R3": "2.2 M", "R4": "1 M",
    "C1": "100 nF", "C2": "100 nF", "C4": "100 nF", "C3": "100 uF 10 V low-ESR, at the driver",
}

# net -> list of (part, pin)
NETS = {
    "VPANEL": [("PV1", "+"), ("U2", "DCIN+"), ("R3", "1")],
    "VBAT": [("BT1", "+"), ("U2", "BATT+"), ("U2", "BATT pad"), ("R1", "1")],
    "VSYS": [("U2", "LOAD+"), ("U1", "BAT+ pad"), ("U3", "VM"), ("C3", "+")],
    "GND": [("PV1", "-"), ("U2", "DCIN-"), ("BT1", "-"), ("U2", "BATT-"), ("U2", "LOAD-"), ("U2", "GND"),
            ("RT1", "2"), ("U1", "BAT- pad"), ("U1", "GND"), ("U3", "GND"), ("M1", "1 GND"), ("R2", "2"),
            ("R4", "2"), ("C1", "2"), ("C2", "2"), ("C3", "-"), ("SW1", "2"), ("C4", "2")],
    "NTC": [("RT1", "1"), ("U2", "TH"), ("U1", "GPIO4 pad")],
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
    ("BAT+ pad (back)", "-", "VSYS", "power in", "Supply from the charger's LOAD output (3.0-4.5 V)"),
    ("BAT- pad (back)", "-", "GND", "power", "Ground"),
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
    ("D10", "GPIO18", "CHG_STAT", "in", "Low while charging (charger S2)"),
    ("GPIO4 pad (back, MTMS)", "GPIO4 (ADC1_CH4)", "NTC", "analog in",
     "Cell temperature: the charger feeds 38 uA through the NTC while the panel powers it"),
    ("GND", "-", "GND", "power", "Ground"),
    ("5V, 3V3", "-", "not connected", "-", "USB-C stays free for flashing and slow charging"),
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
        self.fig, self.ax = plt.subplots(figsize=(20, 12))
        self.ax.set_xlim(0, 200)
        self.ax.set_ylim(0, 120)
        self.ax.set_aspect("equal")
        self.ax.axis("off")
        self.pins = {}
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

    def connect(self, net, a, b, via=(), color=SIG, label=True, label_at=None):
        """Wire from pin a to pin b through optional corner points."""
        assert a in NETS_OF and NETS_OF[a] == net, (a, net)
        assert b in NETS_OF and NETS_OF[b] == net, (b, net)
        pa, pb = self.pins[a][:2], self.pins[b][:2]
        self.wire(net, [pa, *via, pb], color, net if label else None, label_at)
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

    def two_pin(self, ref, x, y, horizontal=True, value=None):
        """Small passive between (x, y) and 8 units further; returns its two pin positions."""
        value = value or PARTS[ref]
        if horizontal:
            self.ax.add_patch(Rectangle((x + 2, y - 1.2), 4, 2.4, fc="white", ec=INK, lw=1.4, zorder=3))
            self.ax.plot([x, x + 2], [y, y], color=INK, lw=1.5)
            self.ax.plot([x + 6, x + 8], [y, y], color=INK, lw=1.5)
            self.ax.text(x + 4, y + 1.8, f"{ref} {value}", ha="center", va="bottom", fontsize=8.5)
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
    s.block("BT1", 4, 64, 26, 16, "18650 pack + protection", right=[("+", 76), ("-", 68)])
    s.block("RT1", 4, 40, 26, 12, "NTC 10 k (on the cell)", right=[("1", 48), ("2", 44)])
    s.block("U2", 52, 38, 34, 72, "Charger bq25185 (#6091)",
            left=[("DCIN+", 104), ("DCIN-", 98), ("BATT+", 76), ("BATT-", 68), ("TH", 48), ("GND", 44)],
            right=[("LOAD+", 104), ("LOAD-", 98), ("BATT pad", 82), ("/CE", 74), ("S2", 68)])
    s.block("U1", 112, 38, 36, 76, "XIAO ESP32C6",
            left=[("BAT+ pad", 108), ("BAT- pad", 102), ("D0 / GPIO0", 94), ("D2 / GPIO2", 88),
                  ("D7 / GPIO17", 74), ("D10 / GPIO18", 68), ("D1 / GPIO1", 56), ("GPIO4 pad", 50), ("GND", 44)],
            right=[("D5 / GPIO23", 108), ("D3 / GPIO21", 102), ("D4 / GPIO22", 96),
                   ("D6 / GPIO16", 76), ("D8 / GPIO19", 70), ("D9 / GPIO20", 64)])
    s.block("U3", 166, 92, 22, 20, "Driver DRV8838", left=[("VCC", 108), ("PHASE", 102), ("ENABLE", 96)],
            right=[("OUT1", 106), ("OUT2", 98)], top=[("VM", 172), ("GND", 182)], title_below=True)
    s.block("M1", 166, 52, 22, 28, "Motor + encoder", left=[("4 VCC", 76), ("3 A", 70), ("2 B", 64), ("1 GND", 58)],
            right=[("6 M1", 74), ("5 M2", 66)], title_below=True)
    # power
    s.connect("VPANEL", ("PV1", "+"), ("U2", "DCIN+"), color=PWR)
    s.connect("GND", ("PV1", "-"), ("U2", "DCIN-"), color=GNDC, label=False)
    s.connect("VBAT", ("BT1", "+"), ("U2", "BATT+"), color=PWR)
    s.connect("GND", ("BT1", "-"), ("U2", "BATT-"), color=GNDC, label=False)
    s.connect("NTC", ("RT1", "1"), ("U2", "TH"))
    s.connect("GND", ("RT1", "2"), ("U2", "GND"), color=GNDC, label=False)
    s.connect("VSYS", ("U2", "LOAD+"), ("U1", "BAT+ pad"), via=[(98, 104), (98, 108)], color=PWR, label_at=(92, 104))
    s.flag("GND", ("U2", "LOAD-"), 5)
    s.flag("GND", ("U1", "BAT- pad"), 5)
    s.flag("VBAT", ("U2", "BATT pad"), 5)
    s.flag("GND", ("U1", "GND"), 5)
    # signals charger <-> XIAO
    s.connect("CHG_CE", ("U2", "/CE"), ("U1", "D7 / GPIO17"))
    s.connect("CHG_STAT", ("U2", "S2"), ("U1", "D10 / GPIO18"))
    s.flag("VBAT_SENSE", ("U1", "D0 / GPIO0"), 4)
    s.flag("VPANEL_SENSE", ("U1", "D2 / GPIO2"), 4)
    s.flag("BUTTON", ("U1", "D1 / GPIO1"), 4)
    s.flag("NTC", ("U1", "GPIO4 pad"), 4)
    # XIAO <-> driver, encoder
    s.connect("DRV_VCC", ("U1", "D5 / GPIO23"), ("U3", "VCC"))
    s.connect("MOT_PHASE", ("U1", "D3 / GPIO21"), ("U3", "PHASE"))
    s.connect("MOT_ENABLE", ("U1", "D4 / GPIO22"), ("U3", "ENABLE"))
    s.connect("ENC_VCC", ("U1", "D6 / GPIO16"), ("M1", "4 VCC"))
    s.connect("ENC_A", ("U1", "D8 / GPIO19"), ("M1", "3 A"))
    s.connect("ENC_B", ("U1", "D9 / GPIO20"), ("M1", "2 B"))
    s.flag("GND", ("M1", "1 GND"), 5)
    s.flag("VSYS", ("U3", "VM"), 3.5)
    s.flag("GND", ("U3", "GND"), 3.5)
    s.connect("MOT_M1", ("U3", "OUT1"), ("M1", "6 M1"), via=[(198, 106), (198, 74)], label_at=(193.5, 106))
    s.connect("MOT_M2", ("U3", "OUT2"), ("M1", "5 M2"), via=[(193, 98), (193, 66)], label_at=(193, 60.5))

    # dividers and small parts (bottom row), joined by net names
    def divider(x, top_net, mid_net, r_top, r_bot, cap):
        y = 20
        s.free_tag(top_net, x, y, "left")
        a, b = s.two_pin(r_top, x, y)
        c, d = s.two_pin(r_bot, b[0], y)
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
    # button
    s.free_tag("BUTTON", 128, 20, "left")
    a, b = s.two_pin("SW1", 128, 20, value="button")
    s.ax.plot([b[0], b[0] + 1.5], [20, 20], color=INK, lw=1.5)
    s.free_tag("GND", b[0] + 1.5, 20, "right")
    s.dot(*a)
    e, f = s.two_pin("C4", a[0], 20, horizontal=False)
    s.free_tag("GND", f[0], f[1] - 0.2, "right")
    s.drawn.update({("SW1", "1"), ("SW1", "2"), ("C4", "1"), ("C4", "2")})
    # bulk capacitor
    s.free_tag("VSYS", 160, 20, "left")
    a, b = s.two_pin("C3", 160, 20, value="100 uF, at the driver")
    s.ax.plot([b[0], b[0] + 1.5], [20, 20], color=INK, lw=1.5)
    s.free_tag("GND", b[0] + 1.5, 20, "right")
    s.drawn.update({("C3", "+"), ("C3", "-")})

    s.ax.text(4, 119.5, "Solar curtain robot: wiring", ha="left", va="top", fontsize=15, weight="bold", color=INK)
    notes = ("Same net name = same wire.   Charger board changes: remove the green PWR LED, cut the TH jumper (NTC goes on TH).   "
             "Not connected: U1 5V and 3V3, U2 S1/VS/IS, U3 VIN and SLEEP.")
    s.ax.text(100, 4.5, notes, ha="center", va="center", fontsize=9, color=INK)

    missing = [n for n in seen if n not in s.drawn]
    assert not missing, f"not drawn: {missing}"
    s.fig.savefig(HERE / "schematic.svg", bbox_inches="tight", pad_inches=0.2)
    s.fig.savefig(HERE / "schematic.png", dpi=150, bbox_inches="tight", pad_inches=0.2, facecolor="white")
    plt.close(s.fig)


def write_tables():
    out = ["# Wiring\n", "Generated by `electronics/schematic.py`. Drawing: `schematic.png` / `schematic.svg`.\n",
           "## XIAO ESP32C6 pin table\n", "| XIAO pin | Chip pin | Net | Direction | Use |", "|---|---|---|---|---|"]
    out += [f"| {a} | {b} | {c} | {d} | {e} |" for a, b, c, d, e in XIAO_PINS]
    out += ["", "## Net list\n", "| Net | Connects |", "|---|---|"]
    for net, nodes in NETS.items():
        out.append(f"| {net} | " + ", ".join(f"{p} {pin}" for p, pin in nodes) + " |")
    out += ["", "## Not connected\n"]
    out += [f"- {ref}: {', '.join(pins)}" for ref, pins in NOT_CONNECTED.items()]
    out += ["", "## Parts on the schematic\n", "| Ref | Part |", "|---|---|"]
    out += [f"| {ref} | {desc} |" for ref, desc in PARTS.items()]
    (HERE / "wiring.md").write_text("\n".join(out) + "\n")


if __name__ == "__main__":
    draw()
    write_tables()
    print("wrote schematic.svg, schematic.png, wiring.md")
