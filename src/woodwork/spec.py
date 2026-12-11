"""Closet specification: the single source of truth for a design.

A spec is a JSON file (see docs/spec-reference.md). Everything else - the parts
list, Blender model, FreeCAD model, CNC files and the building plan - is derived
from it. All lengths are millimetres.
"""

from __future__ import annotations

import json
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

HINGE_SIDES = ("L", "R")


class SpecError(ValueError):
    """Raised when a spec is malformed. The message names the offending field."""


@dataclass(frozen=True)
class Material:
    key: str
    name: str
    thickness: float
    color: tuple[float, float, float]


@dataclass(frozen=True)
class Shelf:
    z: float  # underside height above floor
    fixed: bool = False
    setback: float = 20.0  # from the carcass front edge


@dataclass(frozen=True)
class Rail:
    z: float  # centre height above floor
    diameter: float = 25.0


@dataclass(frozen=True)
class Drawers:
    count: int
    top: float  # underside of the fixed cover shelf above the drawer zone


@dataclass(frozen=True)
class Column:
    id: str
    width: float  # centre-to-centre of the panels that bound it (outer face for end columns)
    use: str
    shelves: tuple[Shelf, ...]
    rails: tuple[Rail, ...]
    drawers: Drawers | None
    doors: int
    hinges: tuple[str, ...]


@dataclass(frozen=True)
class Spec:
    name: str
    width: float
    depth: float
    ceiling: tuple[tuple[float, float], ...]  # (x, height) points, piecewise linear
    ceiling_estimated: bool
    top_clearance: float
    plinth_height: float
    plinth_setback: float
    door_gap: float
    hinge_gap: float
    back_rebate: float  # depth of the back-panel rebate in sides, top and bottom; 0 = plain inset back
    sheet: tuple[float, float]
    materials: dict[str, Material]
    columns: tuple[Column, ...]
    site_notes: tuple[str, ...] = ()
    room: bool = True
    source: dict[str, Any] = field(default_factory=dict, compare=False, repr=False)

    # derived convenience values -------------------------------------------------
    @property
    def t(self) -> float:
        return self.materials["carcass"].thickness

    @property
    def t_back(self) -> float:
        return self.materials["back"].thickness

    @property
    def t_front(self) -> float:
        return self.materials["fronts"].thickness

    @property
    def carcass_depth(self) -> float:
        return self.depth - self.t_front - self.hinge_gap

    @property
    def inner_depth(self) -> float:
        return self.carcass_depth - self.t_back

    @property
    def bottom_top(self) -> float:
        return self.plinth_height + self.t

    def partition_centers(self) -> list[float]:
        xs, acc = [], 0.0
        for col in self.columns[:-1]:
            acc += col.width
            xs.append(acc)
        return xs

    def column_bounds(self) -> list[tuple[float, float]]:
        """Inner x-range of every column, between the panel faces."""
        edges = [0.0, *self.partition_centers(), self.width]
        t, n = self.t, len(self.columns)
        out = []
        for i in range(n):
            a = edges[i] + (t if i == 0 else t / 2)
            b = edges[i + 1] - (t if i == n - 1 else t / 2)
            out.append((a, b))
        return out


DEFAULT_MATERIALS = {
    "carcass": {"name": "18 chipboard, oak décor", "thickness": 18, "color": [0.50, 0.32, 0.17]},
    "back": {"name": "8 HDF, oak décor", "thickness": 8, "color": [0.55, 0.38, 0.22]},
    "fronts": {"name": "18 MDF, white matt", "thickness": 18, "color": [0.86, 0.86, 0.84]},
    "drawer": {"name": "16 chipboard, white", "thickness": 16, "color": [0.90, 0.90, 0.88]},
}


def _req(d: dict, key: str, where: str) -> Any:
    if key not in d:
        raise SpecError(f"{where}: missing required field '{key}'")
    return d[key]


def _num(v: Any, where: str, minimum: float | None = None) -> float:
    if isinstance(v, bool) or not isinstance(v, int | float):
        raise SpecError(f"{where}: expected a number, got {v!r}")
    if minimum is not None and v < minimum:
        raise SpecError(f"{where}: must be >= {minimum}, got {v}")
    return float(v)


def _parse_column(c: dict, i: int) -> Column:
    where = f"columns[{i}]"
    shelves, rails, drawers = [], [], None
    for j, item in enumerate(c.get("interior", [])):
        w = f"{where}.interior[{j}]"
        kind = _req(item, "type", w)
        if kind == "shelf":
            shelves.append(
                Shelf(
                    _num(_req(item, "z", w), f"{w}.z", 0),
                    bool(item.get("fixed", False)),
                    _num(item.get("setback", 20), f"{w}.setback", 0),
                )
            )
        elif kind == "rail":
            rails.append(
                Rail(
                    _num(_req(item, "z", w), f"{w}.z", 0), _num(item.get("diameter", 25), f"{w}.diameter", 10)
                )
            )
        elif kind == "drawers":
            if drawers is not None:
                raise SpecError(f"{w}: only one drawer block per column")
            count = int(_num(_req(item, "count", w), f"{w}.count", 1))
            drawers = Drawers(count, _num(_req(item, "top", w), f"{w}.top", 150))
        else:
            raise SpecError(f"{w}.type: unknown interior item '{kind}' (shelf, rail, drawers)")
    fronts = c.get("fronts", {"doors": 1})
    doors = int(_num(fronts.get("doors", 1), f"{where}.fronts.doors", 0))
    default_hinges = ["L"] if doors == 1 else ["L", "R"] if doors == 2 else ["L"] * doors
    hinges = tuple(fronts.get("hinges", default_hinges))
    if len(hinges) != doors:
        raise SpecError(f"{where}.fronts.hinges: need one hinge side per door ({doors}), got {list(hinges)}")
    for h in hinges:
        if h not in HINGE_SIDES:
            raise SpecError(f"{where}.fronts.hinges: '{h}' is not one of {HINGE_SIDES}")
    return Column(
        id=str(c.get("id", chr(ord("A") + i))),
        width=_num(_req(c, "width", where), f"{where}.width", 150),
        use=str(c.get("use", "")),
        shelves=tuple(sorted(shelves, key=lambda s: s.z)),
        rails=tuple(sorted(rails, key=lambda r: r.z)),
        drawers=drawers,
        doors=doors,
        hinges=hinges,
    )


def parse_spec(data: dict) -> Spec:
    if not isinstance(data, dict):
        raise SpecError("spec: expected a JSON object")
    width = _num(_req(data, "width", "spec"), "width", 300)
    depth = _num(_req(data, "depth", "spec"), "depth", 200)

    ceil = data.get("ceiling", {})
    if isinstance(ceil, int | float):
        ceil = {"profile": [[0, ceil], [width, ceil]]}
    prof_raw = _req(ceil, "profile", "ceiling")
    if not isinstance(prof_raw, list) or len(prof_raw) < 1:
        raise SpecError("ceiling.profile: expected a list of [x, height] points")
    profile = []
    for k, p in enumerate(prof_raw):
        if not (isinstance(p, list | tuple) and len(p) == 2):
            raise SpecError(f"ceiling.profile[{k}]: expected [x, height]")
        profile.append((_num(p[0], f"ceiling.profile[{k}][0]"), _num(p[1], f"ceiling.profile[{k}][1]", 300)))
    if len(profile) == 1:
        profile.append((width, profile[0][1]))
    xs = [p[0] for p in profile]
    if xs != sorted(xs) or len(set(xs)) != len(xs):
        raise SpecError("ceiling.profile: x values must be strictly increasing")

    mats_raw = {k: dict(v) for k, v in DEFAULT_MATERIALS.items()}
    for k, v in data.get("materials", {}).items():
        mats_raw.setdefault(k, {}).update(v)
    materials = {}
    for k, v in mats_raw.items():
        color = tuple(float(c) for c in v.get("color", [0.8, 0.8, 0.8]))
        if len(color) != 3:
            raise SpecError(f"materials.{k}.color: expected [r, g, b]")
        materials[k] = Material(
            k,
            str(_req(v, "name", f"materials.{k}")),
            _num(_req(v, "thickness", f"materials.{k}"), f"materials.{k}.thickness", 3),
            color,
        )  # type: ignore[arg-type]

    cols_raw = _req(data, "columns", "spec")
    if not isinstance(cols_raw, list) or not cols_raw:
        raise SpecError("columns: expected a non-empty list")
    columns = tuple(_parse_column(c, i) for i, c in enumerate(cols_raw))
    total = sum(c.width for c in columns)
    if abs(total - width) > 0.5:
        raise SpecError(f"columns: widths add up to {total:g}, but width is {width:g}")
    ids = [c.id for c in columns]
    if len(set(ids)) != len(ids):
        raise SpecError(f"columns: ids must be unique, got {ids}")

    plinth = data.get("plinth", {})
    sheet = data.get("sheet", {})
    return Spec(
        name=str(data.get("name", "Closet")),
        width=width,
        depth=depth,
        ceiling=tuple(profile),
        ceiling_estimated=bool(ceil.get("estimated", False)),
        top_clearance=_num(data.get("top_clearance", 0), "top_clearance", 0),
        plinth_height=_num(plinth.get("height", 80), "plinth.height", 0),
        plinth_setback=_num(plinth.get("setback", 50), "plinth.setback", 0),
        door_gap=_num(data.get("door_gap", 3), "door_gap", 0),
        hinge_gap=_num(data.get("hinge_gap", 2), "hinge_gap", 0),
        back_rebate=_num(data.get("back_rebate", 0), "back_rebate", 0),
        sheet=(
            _num(sheet.get("length", 2800), "sheet.length", 500),
            _num(sheet.get("width", 2070), "sheet.width", 300),
        ),
        materials=materials,
        columns=columns,
        site_notes=tuple(str(s) for s in data.get("site_notes", [])),
        room=bool(data.get("room", True)),
        source=data,
    )


def load_spec(path: str | Path) -> Spec:
    p = Path(path)
    try:
        data = json.loads(p.read_text())
    except json.JSONDecodeError as e:
        raise SpecError(f"{p}: invalid JSON ({e})") from e
    return parse_spec(data)
