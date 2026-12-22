# /// script
# requires-python = ">=3.10,<3.13"
# dependencies = ["cadquery==2.8.0"]
# ///
"""Meshes of the curtain robot for the 3D page.

    uv run cad/export_web.py        # writes showcase/parts.json

One JSON array, one part per line: {"name", "v": x,y,z in 1/100 mm, "t": triangle corner indices}.
Corners are not shared between CAD faces, so smooth normals can be computed per face.
Parts are in the body frame with the swing arm at mid travel; yokes, spool, spring cup and the parts of the battery box
are in their own frame.
"""
from __future__ import annotations

import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import curtain_robot as cr  # noqa: E402

OUT = Path(__file__).resolve().parent.parent / "showcase" / "parts.json"


def main():
    b = cr.Build()
    shapes = {
        "body": b.body, "cover": b.cover, "arm": b.arm, "roller": b.roller,
        "yoke_S": b.yoke_s, "yoke_L": b.yoke_l, "spool": b.spool, "cup": b.cup, "panel_frame": b.panel_frame,
        "battery_box": b.pod["battery_box"], "battery_cap": cr.make_battery_cap(), "cable_clip": b.clip,
    }
    lines, total = [], 0
    for name, shape in shapes.items():
        verts, tris = shape.tessellate(0.08, 0.3)
        v = [round(c * 100) for p in verts for c in (p.x, p.y, p.z)]
        t = [i for tri in tris for i in tri]
        total += len(tris)
        lines.append(json.dumps({"name": name, "v": v, "t": t}, separators=(",", ":")))
    OUT.parent.mkdir(exist_ok=True)
    OUT.write_text("[\n" + ",\n".join(lines) + "\n]\n")
    print(f"{OUT.name}: {len(lines)} parts, {total} triangles, {OUT.stat().st_size // 1024} KB")
    # how each rod size sits: the page repeats this maths, these rows are there to check it
    for d in (15, 22, 23, 25, 33, 40):
        size, _, (hole, rz) = b.yoke_for(float(d))
        print(d, size, hole, round(rz, 3), round(rz + cr.rod_centre_above_roller(d), 3), round(cr.arm_angle(rz), 5))
    print("cover screws", cr.cover_screw_positions())


if __name__ == "__main__":
    main()
