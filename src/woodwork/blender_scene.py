"""Render a free-form FreeCAD model in its room, closed and open. Runs inside Blender.

    Blender -b --factory-startup -P blender_scene.py -- OUT_DIR

OUT_DIR is the output folder of a `woodwork.fc` model. The script reads assembly.obj and
panels.json and renders every shot listed in `meta["scene"]` (set as `Model.meta["scene"]`
in the model script) to OUT_DIR/renders/<name>.png. It also saves OUT_DIR/scene.blend.

Everything is in millimetres, in the model's world frame, and nothing about a design lives
here: the model script describes the room, the props and the camera. The scene description
is documented in docs/freeform-models.md.
"""

from __future__ import annotations

import json
import math
import os
import re
import sys

import bpy
from mathutils import Matrix, Vector

MM = 0.001

# Named looks for props and room surfaces: (linear RGB, roughness, metallic).
LOOKS = {
    "wall": ((0.82, 0.80, 0.76), 0.9, 0.0),
    "floor": ((0.33, 0.33, 0.34), 0.6, 0.0),
    "ceramic": ((0.9, 0.9, 0.9), 0.15, 0.0),
    "basin": ((0.6, 0.6, 0.6), 0.2, 0.0),
    "black": ((0.02, 0.02, 0.02), 0.35, 0.8),
    "chrome": ((0.8, 0.8, 0.8), 0.15, 1.0),
    "plate": ((0.85, 0.83, 0.75), 0.4, 0.0),
    "mirror": ((0.9, 0.9, 0.9), 0.02, 1.0),
    "glass": ((0.75, 0.85, 0.85), 0.05, 0.0),
}
# Board materials, matched as a word in the panel's material string when the scene gives no colour for it.
BOARDS = (
    ("mirror", LOOKS["mirror"]),
    ("oak", ((0.50, 0.33, 0.17), 0.5, 0.0)),
    ("walnut", ((0.22, 0.13, 0.07), 0.5, 0.0)),
    ("birch", ((0.72, 0.60, 0.42), 0.6, 0.0)),
    ("plywood", ((0.72, 0.60, 0.42), 0.6, 0.0)),
    ("lacquer", ((0.80, 0.79, 0.76), 0.45, 0.0)),
    ("white", ((0.80, 0.79, 0.76), 0.45, 0.0)),
    ("mdf", ((0.55, 0.42, 0.28), 0.7, 0.0)),
)
DEFAULT_BOARD = ((0.70, 0.56, 0.38), 0.6, 0.0)


def _report(result: dict) -> None:
    path = os.environ.get("WOODWORK_RESULT_FILE")
    if path:
        with open(path, "w") as fh:
            json.dump(result, fh)
    print("WOODWORK_RESULT " + json.dumps(result))


def _key(s: str) -> str:
    return re.sub(r"[^a-z0-9]+", " ", s.lower()).strip()


_materials: dict[str, bpy.types.Material] = {}


def _material(look) -> bpy.types.Material:
    """`look` is a name from LOOKS or {"color": [r, g, b], "rough": .., "metal": ..}."""
    if isinstance(look, str):
        known = {**dict(BOARDS), **LOOKS}
        if look not in known:
            raise SystemExit(f"unknown look {look!r}; use one of {sorted(known)} or give a colour")
        rgb, rough, metal = known[look]
    elif isinstance(look, dict):
        rgb, rough, metal = tuple(look["color"]), look.get("rough", 0.5), look.get("metal", 0.0)
    else:
        rgb, rough, metal = look
    name = f"{rgb}-{rough}-{metal}"
    if name not in _materials:
        mat = bpy.data.materials.new(look if isinstance(look, str) else "Board")
        mat.use_nodes = True
        bsdf = mat.node_tree.nodes["Principled BSDF"]
        bsdf.inputs["Base Color"].default_value = (*rgb, 1)
        bsdf.inputs["Roughness"].default_value = rough
        bsdf.inputs["Metallic"].default_value = metal
        _materials[name] = mat
    return _materials[name]


def _board_look(material: str, overrides: dict):
    if material in overrides:
        return overrides[material]
    words = _key(material).split()
    for word, look in BOARDS:
        if word in words or any(w.startswith(word) for w in words):
            return look
    return DEFAULT_BOARD


def _box(name, lo, hi, mat):
    bpy.ops.mesh.primitive_cube_add(size=1)
    obj = bpy.context.object
    obj.name = name
    obj.scale = tuple((b - a) * MM for a, b in zip(lo, hi, strict=True))
    obj.location = tuple((a + b) / 2 * MM for a, b in zip(lo, hi, strict=True))
    obj.data.materials.append(mat)
    return obj


def _prism(name, profile, y0, y1, mat):
    """An x-z profile extruded along y."""
    n = len(profile)
    verts = [(x * MM, y0 * MM, z * MM) for x, z in profile] + [(x * MM, y1 * MM, z * MM) for x, z in profile]
    faces = [tuple(range(n)), tuple(range(2 * n - 1, n - 1, -1))]
    faces += [(i, (i + 1) % n, (i + 1) % n + n, i + n) for i in range(n)]
    mesh = bpy.data.meshes.new(name)
    mesh.from_pydata(verts, [], faces)
    obj = bpy.data.objects.new(name, mesh)
    bpy.context.scene.collection.objects.link(obj)
    mesh.materials.append(mat)
    return obj


def _cone(name, at, z, r, mat, axis="Z"):
    """A cylinder or cone. `at` is its centre line: (x, y) for a Z axis, (y, z) for X, (x, z) for Y."""
    lo, hi = z
    bpy.ops.mesh.primitive_cone_add(vertices=64, radius1=r[0] * MM, radius2=r[1] * MM, depth=(hi - lo) * MM)
    obj = bpy.context.object
    obj.name = name
    mid = (lo + hi) / 2
    if axis == "Z":
        obj.location = (at[0] * MM, at[1] * MM, mid * MM)
    elif axis == "X":
        obj.rotation_euler = (0, math.pi / 2, 0)
        obj.location = (mid * MM, at[0] * MM, at[1] * MM)
    else:
        obj.rotation_euler = (-math.pi / 2, 0, 0)
        obj.location = (at[0] * MM, mid * MM, at[1] * MM)
    obj.data.materials.append(mat)
    bpy.ops.object.shade_smooth()
    return obj


def _look_at(obj, target) -> None:
    obj.rotation_euler = (Vector(target) - obj.location).to_track_quat("-Z", "Y").to_euler()


def main(out_dir: str) -> None:
    with open(os.path.join(out_dir, "panels.json")) as fh:
        data = json.load(fh)
    scene = data["meta"].get("scene")
    if not scene or not scene.get("shots"):
        raise SystemExit(
            'panels.json has no meta["scene"]["shots"]: set Model.meta["scene"] in the model script'
        )
    scn = bpy.context.scene
    for obj in list(scn.objects):
        bpy.data.objects.remove(obj, do_unlink=True)

    # --- the furniture --------------------------------------------------------------------
    bpy.ops.wm.obj_import(
        filepath=os.path.join(out_dir, "assembly.obj"),
        global_scale=MM,
        forward_axis="Y",
        up_axis="Z",
        use_split_groups=True,
    )
    bpy.context.view_layer.update()  # the importer scales through the object matrix
    imported = {_key(o.name): o for o in scn.objects if o.type == "MESH"}
    parts: dict[str, bpy.types.Object] = {}
    for p in data["panels"]:
        obj = imported.get(_key(f"{p['cut_id']} {p['name']}"))
        if obj is None:
            raise SystemExit(f"panel {p['name']!r} is missing from assembly.obj; rerun the model")
        obj.data.materials.clear()
        obj.data.materials.append(_material(_board_look(p["material"], scene.get("materials", {}))))
        parts[p["name"]] = obj

    def part(name: str):
        if name not in parts:
            raise SystemExit(f"scene refers to an unknown panel {name!r}")
        return parts[name]

    # --- room and props ---------------------------------------------------------------------
    for i, prop in enumerate(scene.get("props", [])):
        name = prop.get("name", f"Prop {i}")
        mat = _material(prop.get("look", "wall"))
        kind = prop["kind"]
        if kind == "box":
            obj = _box(name, prop["min"], prop["max"], mat)
        elif kind == "prism":
            obj = _prism(name, prop["profile"], prop["y"][0], prop["y"][1], mat)
        elif kind == "cone":
            obj = _cone(name, prop["at"], prop["z"], prop["r"], mat, prop.get("axis", "Z"))
        else:
            raise SystemExit(f"unknown prop kind {kind!r}")
        if prop.get("parent"):  # moves with that panel when the scene opens
            parent = part(prop["parent"])
            obj.parent = parent
            obj.matrix_parent_inverse = parent.matrix_world.inverted()

    # --- light and camera ---------------------------------------------------------------------
    world = bpy.data.worlds.new("World")
    world.use_nodes = True
    world.node_tree.nodes["Background"].inputs["Color"].default_value = (1, 1, 1, 1)
    world.node_tree.nodes["Background"].inputs["Strength"].default_value = scene.get("world", 0.25)
    scn.world = world
    for i, spec in enumerate(scene.get("lights", [])):
        light = bpy.data.lights.new(f"Light {i}", "AREA")
        light.energy, light.size = spec.get("power", 60), spec.get("size", 2000) * MM
        lo = bpy.data.objects.new(f"Light {i}", light)
        scn.collection.objects.link(lo)
        lo.location = tuple(c * MM for c in spec["at"])
        _look_at(lo, tuple(c * MM for c in spec["target"]))

    cam_data = bpy.data.cameras.new("Camera")
    cam = bpy.data.objects.new("Camera", cam_data)
    scn.collection.objects.link(cam)
    scn.camera = cam
    scn.render.engine = "CYCLES"  # mirrors and soft interior light need path tracing
    scn.cycles.samples = int(os.environ.get("WOODWORK_SAMPLES", "96"))
    scn.cycles.use_denoising = True
    scn.render.resolution_x, scn.render.resolution_y = scene.get("resolution", (1600, 1200))
    scn.view_settings.view_transform = "AgX"  # Standard clips white rooms to a blank image
    renders = os.path.join(out_dir, "renders")
    os.makedirs(renders, exist_ok=True)

    def shoot(shot) -> str:
        cam.location = tuple(c * MM for c in shot["at"])
        _look_at(cam, tuple(c * MM for c in shot["target"]))
        cam_data.type = "ORTHO" if shot.get("ortho") else "PERSP"
        if shot.get("ortho"):
            cam_data.ortho_scale = shot["ortho"] * MM
        cam_data.lens = shot.get("lens", 26.0)
        scn.render.filepath = os.path.join(renders, shot["name"] + ".png")
        bpy.ops.render.render(write_still=True)
        return scn.render.filepath

    written = [shoot(s) for s in scene["shots"] if not s.get("open")]

    # --- open: drawers out, doors swung ---------------------------------------------------------
    open_shots = [s for s in scene["shots"] if s.get("open")]
    if open_shots:
        for action in scene.get("open", []):
            for name in action["names"]:
                obj = part(name)
                if "move" in action:
                    obj.matrix_world = (
                        Matrix.Translation(tuple(c * MM for c in action["move"])) @ obj.matrix_world
                    )
                else:
                    px, py = action["pivot"][0] * MM, action["pivot"][1] * MM
                    turn = Matrix.Translation((px, py, 0)) @ Matrix.Rotation(
                        math.radians(action["angle"]), 4, "Z"
                    )
                    obj.matrix_world = turn @ Matrix.Translation((-px, -py, 0)) @ obj.matrix_world
        bpy.context.view_layer.update()
        written += [shoot(s) for s in open_shots]
    blend = os.path.join(out_dir, "scene.blend")
    bpy.ops.wm.save_as_mainfile(filepath=blend)
    _report({"renders": written, "blend": blend, "objects": len(parts)})


if __name__ == "__main__":
    main(sys.argv[sys.argv.index("--") + 1])
