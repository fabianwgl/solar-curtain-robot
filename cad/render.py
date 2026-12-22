# /// script
# requires-python = ">=3.10,<3.13"
# dependencies = ["cadquery==2.8.0"]
# ///
"""Off-screen pictures of the curtain robot (no window opens).

    uv run cad/render.py            # writes PNGs to cad/out/
    uv run cad/render.py battery    # only the pictures whose name contains "battery"
"""
from __future__ import annotations

import sys
from pathlib import Path

from vtkmodules.vtkCommonCore import vtkPoints
from vtkmodules.vtkCommonDataModel import vtkCellArray, vtkPolyData
from vtkmodules.vtkFiltersCore import vtkFeatureEdges, vtkPolyDataNormals
from vtkmodules.vtkIOImage import vtkPNGWriter
from vtkmodules.vtkRenderingCore import (vtkActor, vtkPolyDataMapper, vtkRenderer, vtkRenderWindow,
                                         vtkWindowToImageFilter)
import vtkmodules.vtkRenderingOpenGL2  # noqa: F401  (registers the renderer)

sys.path.insert(0, str(Path(__file__).resolve().parent))
import curtain_robot as cr  # noqa: E402

OUT = cr.OUT
COLORS = {
    "body": (0.93, 0.93, 0.90), "cover": (0.78, 0.78, 0.76), "arm": (0.96, 0.58, 0.12),
    "roller": (0.96, 0.58, 0.12), "yoke": (0.93, 0.93, 0.90), "spool": (0.96, 0.58, 0.12),
    "rod": (0.60, 0.62, 0.66), "oring": (0.12, 0.12, 0.12), "motor": (0.78, 0.66, 0.30),
    "cell": (0.20, 0.55, 0.88), "charger": (0.10, 0.50, 0.28), "xiao": (0.10, 0.50, 0.28),
    "driver": (0.10, 0.50, 0.28), "panel_frame": (0.78, 0.78, 0.76), "panel": (0.07, 0.10, 0.32),
    "cup": (0.96, 0.58, 0.12), "spring": (0.72, 0.72, 0.75), "bearing": (0.72, 0.72, 0.75),
    "battery": (0.93, 0.93, 0.90), "clip": (0.96, 0.58, 0.12), "usb_board": (0.10, 0.50, 0.28), "power_board": (0.10, 0.50, 0.28), "switch": (0.75, 0.20, 0.15),
    "usb_plug": (0.22, 0.22, 0.24), "plug": (0.22, 0.22, 0.24), "ntc": (0.15, 0.15, 0.16), "fuse": (0.10, 0.50, 0.28), "cap_screw": (0.72, 0.72, 0.75),
}


def color_of(name):
    key = next((k for k in sorted(COLORS, key=len, reverse=True) if name.startswith(k)), "body")
    return COLORS[key]


def actors_for(shape, color, opacity=1.0, offset=(0, 0, 0)):
    verts, tris = shape.tessellate(0.05, 0.2)
    pts = vtkPoints()
    for v in verts:
        pts.InsertNextPoint(v.x + offset[0], v.y + offset[1], v.z + offset[2])
    cells = vtkCellArray()
    for a, b, c in tris:
        cells.InsertNextCell(3)
        cells.InsertCellPoint(a)
        cells.InsertCellPoint(b)
        cells.InsertCellPoint(c)
    poly = vtkPolyData()
    poly.SetPoints(pts)
    poly.SetPolys(cells)
    normals = vtkPolyDataNormals()
    normals.SetInputData(poly)
    normals.SetFeatureAngle(35)
    normals.SplittingOn()
    mapper = vtkPolyDataMapper()
    mapper.SetInputConnection(normals.GetOutputPort())
    surf = vtkActor()
    surf.SetMapper(mapper)
    surf.GetProperty().SetColor(*color)
    surf.GetProperty().SetOpacity(opacity)
    surf.GetProperty().SetAmbient(0.35)
    surf.GetProperty().SetDiffuse(0.7)
    surf.GetProperty().SetSpecular(0.1)
    fe = vtkFeatureEdges()
    fe.SetInputData(poly)
    fe.BoundaryEdgesOn()
    fe.FeatureEdgesOn()
    fe.SetFeatureAngle(35)
    fe.ManifoldEdgesOff()
    fe.NonManifoldEdgesOff()
    fe.ColoringOff()
    em = vtkPolyDataMapper()
    em.SetInputConnection(fe.GetOutputPort())
    em.SetResolveCoincidentTopologyToPolygonOffset()
    edge = vtkActor()
    edge.SetMapper(em)
    edge.GetProperty().SetColor(0.15, 0.15, 0.15)
    edge.GetProperty().SetLineWidth(1.2)
    edge.GetProperty().SetOpacity(min(1.0, opacity + 0.4))
    return [surf, edge]


def render(scenes, path, size=(1800, 1100), position=(1, -1, 0.6), focus=None, parallel=True, zoom=1.0):
    """scenes: list of (parts dict, offset, {name: opacity} overrides, hidden names)."""
    ren = vtkRenderer()
    ren.SetBackground(1, 1, 1)
    for parts, offset, opacity, hidden in scenes:
        for name, shape in parts.items():
            if any(name.startswith(h) for h in hidden):
                continue
            op = next((v for k, v in opacity.items() if name.startswith(k)), 1.0)
            for a in actors_for(shape, color_of(name), op, offset):
                ren.AddActor(a)
    win = vtkRenderWindow()
    win.SetOffScreenRendering(1)
    see_through = any(v < 1.0 for _, _, opacity, _ in scenes for v in opacity.values())
    if see_through:                      # correct ordering of see-through parts
        win.SetAlphaBitPlanes(1)
        win.SetMultiSamples(0)
        ren.SetUseDepthPeeling(1)
        ren.SetMaximumNumberOfPeels(12)
        ren.SetOcclusionRatio(0.0)
    else:
        win.SetMultiSamples(8)
    win.AddRenderer(ren)
    win.SetSize(*size)
    cam = ren.GetActiveCamera()
    ren.ResetCamera()
    fx, fy, fz = focus or cam.GetFocalPoint()
    d = 800.0
    n = sum(c * c for c in position) ** 0.5
    cam.SetFocalPoint(fx, fy, fz)
    cam.SetPosition(fx + position[0] / n * d, fy + position[1] / n * d, fz + position[2] / n * d)
    cam.SetViewUp(0, 0, 1)
    cam.SetParallelProjection(parallel)
    ren.ResetCamera()
    cam.Zoom(zoom)
    ren.ResetCameraClippingRange()
    win.Render()
    w2i = vtkWindowToImageFilter()
    w2i.SetInput(win)
    w2i.Update()
    wr = vtkPNGWriter()
    wr.SetFileName(str(path))
    wr.SetInputConnection(w2i.GetOutputPort())
    wr.Write()
    print("wrote", path)


def main():
    OUT.mkdir(exist_ok=True)
    only = sys.argv[1] if len(sys.argv) > 1 else ""
    b = cr.Build()
    p25, _ = b.placed(25.0)

    def shot(name, scenes, **kw):
        if only in name:
            render(scenes, OUT / f"{name}.png", **kw)

    # 1. whole robot on a 25 mm rod, seen from the room side
    shot("view_room_side_25mm", [(p25, (0, 0, 0), {}, [])], position=(0.8, 1.0, 0.55), zoom=1.6)
    # 2. same, from the window side (solar panel)
    shot("view_window_side_25mm", [(p25, (0, 0, 0), {}, [])], position=(-0.8, -1.0, 0.45), zoom=1.6)
    # 3. inside: body and cover see-through, from below on the room side
    shot("view_inside_25mm", [(p25, (0, 0, 0), {"body": 0.18, "cover": 0.12}, ["panel"])], position=(0.5, 1.0, -0.75), zoom=1.6)
    # 4. three rod sizes, looking along the rod
    scenes = []
    for i, d in enumerate((15.0, 25.0, 40.0)):
        parts, _ = b.placed(d)
        scenes.append((parts, (0, (i - 1) * 130.0, 0), {}, []))
    shot("view_rods_15_25_40mm", scenes, size=(2000, 1000), position=(1.0, 0.0, 0.0), zoom=1.9)
    # 5. side view (along Y), body see-through: arm, roller, springs
    shot("view_side_25mm", [(p25, (0, 0, 0), {"body": 0.15, "cover": 0.4}, ["panel", "usb", "power_board", "xiao", "driver"])],
         size=(2000, 1000), position=(0.0, 1.0, 0.0), zoom=1.6)
    # 6. battery box, from the room side: closed, cut open, taken apart. 7. its back with the rail and the two clips
    half = cr.box(-60, 60, 0, 60, -10, 200)
    opened = {k: (v.cut(half) if k in ("battery_box", "battery_cap") else v) for k, v in b.pod.items() if k != "cap_screw_1"}
    lift = {"battery_cap": 86, "cap_screw": 102, "plug": 114, "charger": 76, "cell": 70, "ntc": 70, "fuse": 70, "switch": 70}
    apart = {k: v.translate(cr.V(0, 0, next((z for n, z in lift.items() if k.startswith(n)), 0))) for k, v in b.pod.items()}
    shot("view_battery_box", [(b.pod, (70, 0, 0), {}, []), (opened, (0, 0, 0), {}, []), (apart, (-75, 0, 0), {}, [])],
         size=(1400, 1400), position=(-0.35, 1.0, 0.35), zoom=1.12)
    shot("view_battery_clips", [(b.pod, (0, 0, 0), {}, [])], size=(1000, 1500), position=(-0.8, -1.0, 0.35), zoom=1.4)


if __name__ == "__main__":
    main()
