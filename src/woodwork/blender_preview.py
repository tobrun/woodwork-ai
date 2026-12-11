"""Render a preview image of a mesh (FreeCAD assembly.obj or .stl) headless in Blender.

    Blender -b --factory-startup -P blender_preview.py -- MODEL.obj OUT.png

OBJ keeps parts separate, so each part gets its own colour.
"""

from __future__ import annotations

import json
import os
import sys

import bpy
from mathutils import Vector


def _report(result: dict) -> None:
    """Hand the result to the woodwork CLI (file) and print it for interactive use."""
    path = os.environ.get("WOODWORK_RESULT_FILE")
    if path:
        with open(path, "w") as fh:
            json.dump(result, fh)
    print("WOODWORK_RESULT " + json.dumps(result))


def main(argv: list[str]) -> None:
    args = argv[argv.index("--") + 1 :]
    stl, out = args[0], args[1]
    scn = bpy.context.scene
    for obj in list(scn.objects):
        bpy.data.objects.remove(obj, do_unlink=True)
    if not os.path.exists(stl):
        raise SystemExit(f"no such file: {stl}")
    if stl.lower().endswith(".obj"):
        bpy.ops.wm.obj_import(
            filepath=stl, global_scale=0.001, forward_axis="Y", up_axis="Z", use_split_groups=True
        )
    else:
        bpy.ops.wm.stl_import(filepath=stl, global_scale=0.001)
    objs = [o for o in scn.objects if o.type == "MESH"]
    lo = Vector((1e9, 1e9, 1e9))
    hi = Vector((-1e9, -1e9, -1e9))
    for o in objs:
        for c in o.bound_box:
            w = o.matrix_world @ Vector(c)
            lo = Vector(min(a, b) for a, b in zip(lo, w, strict=False))
            hi = Vector(max(a, b) for a, b in zip(hi, w, strict=False))
    center, size = (lo + hi) / 2, (hi - lo).length
    cam_data = bpy.data.cameras.new("Preview")
    cam_data.lens = 40
    cam = bpy.data.objects.new("Preview", cam_data)
    scn.collection.objects.link(cam)
    cam.location = center + Vector((0.9, -1.6, 0.9)).normalized() * size * 1.55
    cam.rotation_euler = (center - cam.location).to_track_quat("-Z", "Y").to_euler()
    scn.camera = cam
    # Workbench: flat studio light, cavity and outlines read best for technical previews.
    scn.render.engine = "BLENDER_WORKBENCH"
    sh = scn.display.shading
    sh.light = "STUDIO"
    sh.color_type = "RANDOM" if len(objs) > 1 else "SINGLE"
    sh.single_color = (0.78, 0.62, 0.44)
    sh.show_cavity = True
    sh.cavity_type = "BOTH"
    sh.show_object_outline = True
    sh.object_outline_color = (0.1, 0.1, 0.1)
    sh.background_type = "VIEWPORT"
    sh.background_color = (0.93, 0.94, 0.95)
    scn.display.render_aa = "16"
    scn.render.resolution_x, scn.render.resolution_y = 1400, 1050
    scn.view_settings.view_transform = "Standard"
    scn.render.filepath = out
    bpy.ops.render.render(write_still=True)
    _report({"preview": out, "objects": len(objs)})


if __name__ == "__main__":
    main(sys.argv)
