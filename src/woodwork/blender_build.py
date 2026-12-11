"""Build a woodwork design in Blender from parts.json (written by `woodwork build`).

This file is a standalone bpy script: it only needs bpy and the JSON, so it runs
both inside a live Blender session (through the Blender MCP) and headless.

Headless:
    Blender -b --factory-startup -P blender_build.py -- PARTS_JSON [--render OUT_DIR] [--save FILE.blend]

Through the Blender MCP (execute_blender_code):
    ns = {"__name__": "woodwork"}
    exec(open("<repo>/src/woodwork/blender_build.py").read(), ns)
    result = ns["build"]("<project>/out/parts.json")
    # optional: result["renders"] = ns["render"]("<project>/out/renders")

Everything goes into its own scene ("Woodwork: <name>"), so other scenes in the
open file are never touched. Objects are named "<cut id> <part name>" and carry
the part uid and cut id as custom properties, so feedback can name parts.
"""

from __future__ import annotations

import json
import os
import sys

import bmesh
import bpy
from mathutils import Vector

MM = 0.001
GROUP_COLLECTIONS = {
    "carcass": "Carcass",
    "shelves": "Shelves",
    "back": "Back",
    "plinth": "Plinth",
    "fronts": "Fronts",
    "drawers": "Drawers",
}


def _scene(name: str) -> bpy.types.Scene:
    title = f"Woodwork: {name}"
    scn = bpy.data.scenes.get(title) or bpy.data.scenes.new(title)
    for coll in list(scn.collection.children):
        for obj in list(coll.all_objects):
            bpy.data.objects.remove(obj, do_unlink=True)
        for child in list(coll.children_recursive):
            bpy.data.collections.remove(child)
        bpy.data.collections.remove(coll)
    for obj in list(scn.collection.objects):
        bpy.data.objects.remove(obj, do_unlink=True)
    win = getattr(bpy.context, "window", None)
    if win is not None:
        win.scene = scn
    return scn


def _collection(scn: bpy.types.Scene, name: str) -> bpy.types.Collection:
    c = bpy.data.collections.new(name)
    scn.collection.children.link(c)
    return c


def _material(name: str, rgb, rough: float = 0.55, metal: float = 0.0) -> bpy.types.Material:
    m = bpy.data.materials.get(name) or bpy.data.materials.new(name)
    m.use_nodes = True
    bsdf = m.node_tree.nodes.get("Principled BSDF")
    bsdf.inputs["Base Color"].default_value = (*rgb, 1.0)
    bsdf.inputs["Roughness"].default_value = rough
    bsdf.inputs["Metallic"].default_value = metal
    m.diffuse_color = (*rgb, 1.0)
    return m


def _prism(name: str, profile, y0: float, y1: float, mat, coll) -> bpy.types.Object:
    bm = bmesh.new()
    a = [bm.verts.new((x * MM, y0 * MM, z * MM)) for x, z in profile]
    b = [bm.verts.new((x * MM, y1 * MM, z * MM)) for x, z in profile]
    bm.faces.new(a)
    bm.faces.new(list(reversed(b)))
    n = len(profile)
    for i in range(n):
        j = (i + 1) % n
        bm.faces.new((a[i], b[i], b[j], a[j]))
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    me = bpy.data.meshes.new(name)
    bm.to_mesh(me)
    bm.free()
    obj = bpy.data.objects.new(name, me)
    obj.data.materials.append(mat)
    coll.objects.link(obj)
    return obj


def _box(name: str, lo, hi, mat, coll) -> bpy.types.Object:
    prof = [(lo[0], lo[2]), (hi[0], lo[2]), (hi[0], hi[2]), (lo[0], hi[2])]
    return _prism(name, prof, lo[1], hi[1], mat, coll)


def _rod(name: str, a, b, d: float, mat, coll) -> bpy.types.Object:
    va, vb = Vector(a) * MM, Vector(b) * MM
    bm = bmesh.new()
    bmesh.ops.create_cone(
        bm, cap_ends=True, segments=24, radius1=d / 2 * MM, radius2=d / 2 * MM, depth=(vb - va).length
    )
    me = bpy.data.meshes.new(name)
    bm.to_mesh(me)
    bm.free()
    obj = bpy.data.objects.new(name, me)
    obj.location = (va + vb) / 2
    obj.rotation_euler = (vb - va).to_track_quat("Z", "Y").to_euler()
    obj.data.materials.append(mat)
    coll.objects.link(obj)
    return obj


def _room(data: dict, coll, wall_mat, floor_mat) -> None:
    W = data["width"]
    ceiling = data["ceiling"]
    rx0, rx1 = -600.0, W + 700.0

    def ceil_at(x: float) -> float:
        p = ceiling
        if x <= p[0][0]:
            return p[0][1]
        if x >= p[-1][0]:
            return p[-1][1]
        for (x0, z0), (x1, z1) in zip(p, p[1:], strict=False):
            if x0 <= x <= x1:
                return z0 + (z1 - z0) * (x - x0) / (x1 - x0)
        return p[-1][1]

    pts = [(rx0, ceil_at(rx0)), *[(x, z) for x, z in ceiling if rx0 < x < rx1], (rx1, ceil_at(rx1))]
    wall = [(rx0, 0.0), (rx1, 0.0), *reversed(pts)]
    _prism("Room wall", wall, 0.0, 120.0, wall_mat, coll)
    _box("Room floor", (rx0, -3200.0, -20.0), (rx1, 120.0, 0.0), floor_mat, coll)
    for i, ((x0, z0), (x1, z1)) in enumerate(zip(pts, pts[1:], strict=False)):
        slab = [(x0, z0), (x1, z1), (x1, z1 + 50), (x0, z0 + 50)]
        _prism(f"Room ceiling {i + 1}", slab, -2400.0, 120.0, wall_mat, coll)
    _box("Room wall left", (rx0 - 120, -3200.0, 0.0), (rx0, 120.0, ceil_at(rx0) + 50), wall_mat, coll)
    _box("Room wall right", (rx1, -3200.0, 0.0), (rx1 + 120, 120.0, ceil_at(rx1) + 50), wall_mat, coll)


def _look_at(obj, target) -> None:
    d = Vector(target) - obj.location
    obj.rotation_euler = d.to_track_quat("-Z", "Y").to_euler()


def _rig(scn, data: dict, coll) -> None:
    W, D = data["width"] * MM, data["depth"] * MM
    H = max(z for _, z in data["ceiling"]) * MM
    target = (W / 2, -D / 2, H * 0.44)
    world = bpy.data.worlds.get("Woodwork World") or bpy.data.worlds.new("Woodwork World")
    world.use_nodes = True
    bg = world.node_tree.nodes["Background"]
    bg.inputs["Color"].default_value = (0.9, 0.92, 0.95, 1)
    bg.inputs["Strength"].default_value = 0.45
    scn.world = world
    for name, energy, size, loc in (
        ("Key", 250.0, 2.0, (W * 0.17, -2.2 - D, H * 0.92)),
        ("Fill", 90.0, 2.5, (W * 1.13, -2.0 - D, H * 0.5)),
    ):
        ld = bpy.data.lights.new(f"Woodwork {name}", "AREA")
        ld.energy, ld.size = energy * max(1.0, W / 2.3), size
        lo = bpy.data.objects.new(f"Woodwork {name}", ld)
        coll.objects.link(lo)
        lo.location = loc
        _look_at(lo, target)
    cd = bpy.data.cameras.new("Woodwork Camera")
    cd.lens = 24
    cam = bpy.data.objects.new("Woodwork Camera", cd)
    coll.objects.link(cam)
    dist = 1.5 * max(W, H)
    cam.location = (W * 0.15, -dist, H * 0.56)
    _look_at(cam, (W * 0.5, -D * 0.5, H * 0.44))
    scn.camera = cam
    scn.render.engine = "BLENDER_EEVEE"
    scn.render.resolution_x, scn.render.resolution_y = 1400, 960
    scn.render.image_settings.file_format = "JPEG"
    scn.render.image_settings.quality = 88
    scn.view_settings.view_transform = "AgX"
    try:
        scn.view_settings.look = "AgX - Medium High Contrast"
    except TypeError:
        pass
    scn.view_settings.exposure = -1.0


_STATE: dict = {}


def build(parts_json: str, room: bool | None = None) -> dict:
    """Build (or rebuild) the design in its own scene. Returns a summary dict."""
    with open(parts_json) as fh:
        data = json.load(fh)
    scn = _scene(data["name"])
    colls = {g: _collection(scn, name) for g, name in GROUP_COLLECTIONS.items()}
    hw_coll = _collection(scn, "Hardware")
    rig = _collection(scn, "Camera and lights")
    mats = {
        k: _material(f"WW {v['name']}", v["color"], 0.45 if k == "fronts" else 0.55)
        for k, v in data["materials"].items()
    }
    black = _material("WW handle black", (0.03, 0.03, 0.03), 0.35, 1.0)
    chrome = _material("WW rail chrome", (0.8, 0.8, 0.8), 0.15, 1.0)
    count = 0
    for p in data["parts"]:
        obj = _prism(
            f"{p['cut_id']} {p['name']}".strip(),
            p["profile"],
            p["y0"],
            p["y1"],
            mats[p["material"]],
            colls[p["group"]],
        )
        obj["uid"], obj["cut_id"] = p["uid"], p["cut_id"]
        count += 1
    for i, h in enumerate(data["hardware"]):
        g = h.get("geometry")
        if not g:
            continue
        if g["type"] == "rod":
            _rod(f"{h['name']} {i}", g["a"], g["b"], g["d"], chrome, hw_coll)
        elif g["type"] == "box":
            target = colls["fronts"] if h["kind"] == "handle" else hw_coll
            _box(f"{h['name']} {i}", g["min"], g["max"], black, target)
    if data.get("room", True) if room is None else room:
        rc = _collection(scn, "Room")
        _room(
            data,
            rc,
            _material("WW room wall", (0.75, 0.74, 0.72), 0.9),
            _material("WW room floor", (0.12, 0.12, 0.13), 0.8),
        )
    _rig(scn, data, rig)
    _STATE.update({"scene": scn.name})
    return {"scene": scn.name, "parts": count, "collections": [c.name for c in scn.collection.children]}


def render(out_dir: str, views=("closed", "open")) -> dict:
    """Render the current woodwork scene: 'closed' with fronts, 'open' without."""
    scn = bpy.data.scenes[_STATE["scene"]] if "scene" in _STATE else bpy.context.scene
    os.makedirs(out_dir, exist_ok=True)
    fronts = next((c for c in scn.collection.children if c.name.startswith("Fronts")), None)
    out = {}
    for view in views:
        if fronts is not None:
            fronts.hide_render = view == "open"
        scn.render.filepath = os.path.join(out_dir, f"render_{view}.jpg")
        bpy.ops.render.render(write_still=True, scene=scn.name)
        out[view] = scn.render.filepath
    if fronts is not None:
        fronts.hide_render = False
    return out


def show(fronts: bool = True) -> dict:
    """Present the woodwork scene in the live Blender window: through the camera, in
    Rendered shading. `fronts=False` hides the doors and drawer fronts in the viewport,
    to show the interior. Does nothing headless."""
    scn = bpy.data.scenes[_STATE["scene"]] if "scene" in _STATE else bpy.context.scene
    wm = bpy.context.window_manager
    views = 0
    for win in wm.windows if wm else []:
        win.scene = scn
        for area in win.screen.areas:
            if area.type != "VIEW_3D":
                continue
            space = area.spaces.active
            space.shading.type = "RENDERED"  # EEVEE with the scene's own lights: matches the renders
            space.overlay.show_extras = False  # no light, camera or empty gizmos over the model
            space.region_3d.view_perspective = "CAMERA"
            region = next((r for r in area.regions if r.type == "WINDOW"), None)
            if region is not None:
                with bpy.context.temp_override(window=win, area=area, region=region):
                    bpy.ops.view3d.view_center_camera()
            views += 1
    layer = scn.view_layers[0]
    for lc in layer.layer_collection.children:
        if lc.name.startswith("Fronts"):
            lc.hide_viewport = not fronts
    return {"scene": scn.name, "views": views, "fronts": fronts}


def _report(result: dict) -> None:
    """Hand the result to the woodwork CLI (file) and print it for interactive use."""
    path = os.environ.get("WOODWORK_RESULT_FILE")
    if path:
        with open(path, "w") as fh:
            json.dump(result, fh)
    print("WOODWORK_RESULT " + json.dumps(result))


def main(argv: list[str]) -> None:
    args = argv[argv.index("--") + 1 :] if "--" in argv else []
    if not args:
        raise SystemExit("usage: Blender -b -P blender_build.py -- PARTS_JSON [--render DIR] [--save FILE]")
    summary = build(args[0])
    if "--render" in args:
        summary["renders"] = render(args[args.index("--render") + 1])
    if "--save" in args:
        path = os.path.abspath(args[args.index("--save") + 1])
        # make the woodwork scene the one the file opens on
        scn = bpy.data.scenes[summary["scene"]]
        for other in list(bpy.data.scenes):
            if other != scn and not other.objects:
                bpy.data.scenes.remove(other)
        bpy.ops.wm.save_as_mainfile(filepath=path)
        summary["saved"] = path
    _report(summary)


if __name__ == "__main__":
    main(sys.argv)
