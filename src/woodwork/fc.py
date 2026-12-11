"""Panel modelling for FreeCAD, for CNC output. Runs inside `freecadcmd`.

A Model is a set of Panels. A Panel is a flat board with its own frame:
    world = origin + u*U + v*V + w*N,  w in [0, thickness]
face "A" is the +N face (w = thickness), face "B" the -N face (w = 0).
Machining (holes, pockets, edge holes) is given in the panel's flat (u, v)
coordinates, exactly as it appears in the per-panel DXF for the CNC.

Typical script (see .claude/skills/freecad-cnc/SKILL.md):

    from woodwork.fc import Model
    m = Model("Bedside table")
    top = m.panel("Top", 450, 350, 18, origin=(0, 0, 500), U=(1, 0, 0), V=(0, 1, 0))
    top.drill(30, 30, d=8, depth=12, face="B", purpose="dowel")
    m.export("projects/bedside/out/cnc")

Export writes: <name>.FCStd, assembly.step, assembly.stl/.obj (preview), one STEP and
one DXF per panel in panels/, and manifest.json (parts, quantities, checks).
"""

from __future__ import annotations

import glob
import json
import math
import os
import re
from dataclasses import dataclass, field
from typing import Any

from .dxf import part_dxf
from .parts import Op

Vec = tuple[float, float, float]


def _norm(v: Vec) -> Vec:
    n = math.sqrt(sum(c * c for c in v))
    if n < 1e-9:
        raise ValueError(f"zero-length vector {v}")
    return (v[0] / n, v[1] / n, v[2] / n)


def _cross(a: Vec, b: Vec) -> Vec:
    return (a[1] * b[2] - a[2] * b[1], a[2] * b[0] - a[0] * b[2], a[0] * b[1] - a[1] * b[0])


def _slug(s: str) -> str:
    return re.sub(r"[^A-Za-z0-9]+", "_", s).strip("_")


@dataclass
class Panel:
    name: str
    outline: list[tuple[float, float]]  # flat (u, v) contour, counter-clockwise
    thickness: float
    origin: Vec
    U: Vec
    V: Vec
    material: str = "18 board"
    cut_id: str = ""
    qty_group: str = ""  # panels with the same qty_group are one cut-list line
    world_profile: list[tuple[float, float]] | None = None  # closets: x-z profile ...
    y_range: tuple[float, float] | None = None  # ... extruded over y (for bevelled/mitred ends)
    ops: list[Op] = field(default_factory=list)
    notes: list[str] = field(default_factory=list)

    def __post_init__(self) -> None:
        self.U, self.V = _norm(self.U), _norm(self.V)
        if abs(sum(a * b for a, b in zip(self.U, self.V, strict=False))) > 1e-6:
            raise ValueError(f"{self.name}: U and V must be perpendicular")
        self.N = _cross(self.U, self.V)

    # --- duck-typing for woodwork.dxf -------------------------------------------
    @property
    def size(self) -> tuple[float, float]:
        us = [p[0] for p in self.outline]
        vs = [p[1] for p in self.outline]
        return max(us) - min(us), max(vs) - min(vs)

    # --- machining -----------------------------------------------------------------
    def drill(
        self,
        u: float,
        v: float,
        d: float,
        depth: float | None = None,
        face: str = "A",
        purpose: str = "",
        through: bool = False,
    ) -> Panel:
        if depth is None and not through:
            raise ValueError("give depth or through=True")
        self._check_inside(u, v)
        self.ops.append(
            Op(
                "hole",
                face,
                u,
                v,
                d=d,
                depth=self.thickness if through else float(depth),
                purpose=purpose,
                through=through,
            )
        )
        return self

    def pocket(
        self, u0: float, v0: float, u1: float, v1: float, depth: float, face: str = "A", purpose: str = ""
    ) -> Panel:
        self.ops.append(
            Op(
                "pocket",
                face,
                min(u0, u1),
                min(v0, v1),
                depth=depth,
                u1=max(u0, u1),
                v1=max(v0, v1),
                purpose=purpose,
            )
        )
        return self

    def edge_drill(
        self, u: float, v: float, direction: tuple[float, float], d: float, depth: float, purpose: str = ""
    ) -> Panel:
        """Horizontal hole entering an edge at (u, v), drilled along `direction` (in u, v)."""
        n = math.hypot(*direction)
        self.ops.append(
            Op(
                "edge_hole",
                "edge",
                u,
                v,
                d=d,
                depth=depth,
                direction=(direction[0] / n, direction[1] / n),
                purpose=purpose,
            )
        )
        return self

    def _check_inside(self, u: float, v: float) -> None:
        us = [p[0] for p in self.outline]
        vs = [p[1] for p in self.outline]
        if not (min(us) - 1e-6 <= u <= max(us) + 1e-6 and min(vs) - 1e-6 <= v <= max(vs) + 1e-6):
            raise ValueError(f"{self.name}: ({u:.1f}, {v:.1f}) is outside the panel")

    # --- FreeCAD -----------------------------------------------------------------
    def matrix(self):
        import FreeCAD as App

        U, V, N, org = self.U, self.V, self.N, self.origin
        return App.Matrix(
            U[0], V[0], N[0], org[0], U[1], V[1], N[1], org[1], U[2], V[2], N[2], org[2], 0, 0, 0, 1
        )

    def solid(self):
        import FreeCAD as App
        import Part

        if self.world_profile is not None and self.y_range is not None:
            y0, y1 = self.y_range
            pts = [App.Vector(x, y0, z) for x, z in self.world_profile]
            face = Part.Face(Part.makePolygon(pts + pts[:1]))
            shape = face.extrude(App.Vector(0, y1 - y0, 0))
        else:
            pts = [App.Vector(u, v, 0) for u, v in self.outline]
            face = Part.Face(Part.makePolygon(pts + pts[:1]))
            shape = face.extrude(App.Vector(0, 0, self.thickness)).transformGeometry(self.matrix())
        cutters = [c.transformGeometry(self.matrix()) for c in self._local_cutters()]
        if cutters:
            tool = cutters[0].multiFuse(cutters[1:]) if len(cutters) > 1 else cutters[0]
            shape = shape.cut(tool)
        return shape

    def _local_cutters(self):
        import FreeCAD as App
        import Part

        t, eps = self.thickness, 0.5
        out = []
        for op in self.ops:
            if op.kind == "hole":
                depth = t + 2 * eps if op.through else op.depth + eps
                if op.face == "A":
                    base, axis = App.Vector(op.u, op.v, t + eps), App.Vector(0, 0, -1)
                else:
                    base, axis = App.Vector(op.u, op.v, -eps), App.Vector(0, 0, 1)
                out.append(Part.makeCylinder(op.d / 2, depth, base, axis))
            elif op.kind == "pocket":
                w0 = t - op.depth if op.face == "A" else -eps
                h = op.depth + eps
                out.append(Part.makeBox(op.u1 - op.u, op.v1 - op.v, h, App.Vector(op.u, op.v, w0)))
            elif op.kind == "edge_hole":
                du, dv = op.direction
                base = App.Vector(op.u - du * eps, op.v - dv * eps, t / 2)
                out.append(Part.makeCylinder(op.d / 2, op.depth + eps, base, App.Vector(du, dv, 0)))
        return out


class Model:
    def __init__(self, name: str):
        self.name = name
        self.panels: list[Panel] = []
        self.hardware: list[dict[str, Any]] = []

    def panel(
        self,
        name: str,
        length: float,
        width: float,
        thickness: float,
        origin: Vec = (0, 0, 0),
        U: Vec = (1, 0, 0),
        V: Vec = (0, 1, 0),
        material: str = "18 board",
        outline: list[tuple[float, float]] | None = None,
        cut_id: str = "",
    ) -> Panel:
        """A rectangular (or shaped, via `outline`) panel. length runs along U, width along V."""
        p = Panel(
            name,
            outline or [(0, 0), (length, 0), (length, width), (0, width)],
            thickness,
            tuple(origin),
            tuple(U),
            tuple(V),
            material,
            cut_id or f"P{len(self.panels) + 1:02d}",
        )
        self.panels.append(p)
        return p

    def add(self, panel: Panel) -> Panel:
        self.panels.append(panel)
        return panel

    def export(self, out_dir: str, stl: bool = True) -> dict[str, Any]:
        import FreeCAD as App
        import Import
        import Mesh

        panels_dir = os.path.join(out_dir, "panels")
        os.makedirs(panels_dir, exist_ok=True)
        for stale in glob.glob(os.path.join(panels_dir, "*.step")) + glob.glob(
            os.path.join(panels_dir, "*.dxf")
        ):
            os.remove(stale)  # a renamed or removed panel must not leave its old file behind
        doc = App.newDocument(_slug(self.name) or "Model")
        groups: dict[str, Any] = {}
        objs, manifest = [], {"name": self.name, "units": "mm", "panels": [], "checks": []}
        for p in self.panels:
            shape = p.solid()
            grp_name = p.material
            if grp_name not in groups:
                groups[grp_name] = doc.addObject("App::DocumentObjectGroup", _slug(grp_name) or "Group")
                groups[grp_name].Label = grp_name
            obj = doc.addObject("Part::Feature", _slug(f"{p.cut_id}_{p.name}") or "Panel")
            obj.Label = f"{p.cut_id} {p.name}".strip()
            obj.Shape = shape
            groups[grp_name].addObject(obj)
            objs.append(obj)
            base = _slug(f"{p.cut_id}_{p.name}")
            step = os.path.join(out_dir, "panels", base + ".step")
            Import.export([obj], step)
            dxf = os.path.join(out_dir, "panels", base + ".dxf")
            with open(dxf, "w") as fh:
                fh.write(part_dxf(p))
            ok = shape.isValid() and len(shape.Solids) == 1
            if not ok:
                manifest["checks"].append(f"{obj.Label}: solid is not valid or not a single piece")
            manifest["panels"].append(
                {
                    "cut_id": p.cut_id,
                    "name": p.name,
                    "material": p.material,
                    "thickness": p.thickness,
                    "size": [round(s, 2) for s in p.size],
                    "qty_group": p.qty_group or p.cut_id,
                    "ops": {k: sum(1 for o in p.ops if o.kind == k) for k in ("hole", "pocket", "edge_hole")},
                    "volume_cm3": round(shape.Volume / 1000, 1),
                    "valid": ok,
                    "step": os.path.relpath(step, out_dir),
                    "dxf": os.path.relpath(dxf, out_dir),
                    "notes": p.notes,
                }
            )
        doc.recompute()
        fcstd = os.path.join(out_dir, _slug(self.name) + ".FCStd")
        # Saving over an existing document makes FreeCAD keep .FCBak backups; the output is
        # regenerated from the script, so replace it instead.
        for old in glob.glob(os.path.join(out_dir, _slug(self.name) + ".*FCBak")) + [fcstd]:
            if os.path.exists(old):
                os.remove(old)
        doc.saveAs(fcstd)
        Import.export(objs, os.path.join(out_dir, "assembly.step"))
        if stl:
            Mesh.export(objs, os.path.join(out_dir, "assembly.stl"))
            Mesh.export(objs, os.path.join(out_dir, "assembly.obj"))  # keeps parts separate (preview)
        manifest.update(
            {
                "fcstd": os.path.basename(fcstd),
                "assembly_step": "assembly.step",
                "assembly_stl": "assembly.stl" if stl else None,
                "assembly_obj": "assembly.obj" if stl else None,
                "hardware": self.hardware,
            }
        )
        with open(os.path.join(out_dir, "manifest.json"), "w") as fh:
            json.dump(manifest, fh, indent=2)
        App.closeDocument(doc.Name)
        return manifest
