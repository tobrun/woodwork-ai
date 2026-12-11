"""Derive every board, its machining and the hardware from a Spec.

The resulting Design is the single geometry source for the Blender model, the
FreeCAD/CNC model, the cut list and the building plan, so they can never drift
apart.
"""

from __future__ import annotations

import itertools
import math
from dataclasses import dataclass, field
from typing import Any

from .geometry import EPS, OffsetLine, Pt, TopLine, Vec3, board_frame, dedupe
from .spec import Shelf, Spec

# Machining conventions (32 mm system). See docs/cnc-conventions.md.
SYS_FRONT = 37.0
PIN = {"d": 5.0, "depth": 8.0, "pitch": 32.0, "rows": 2}  # rows = +/- positions around nominal
CUP = {"d": 35.0, "depth": 13.0, "offset": 22.5}
PLATE = {"d": 5.0, "depth": 10.0, "half": 16.0}
HINGE_STAGGER = 48.0
DOWEL = {"d": 8.0, "face_depth": 10.0, "face_depth_single": 12.0, "edge_depth": 25.0}
CONFIRMAT = {"face_d": 7.0, "edge_d": 5.0, "edge_depth": 45.0}
RUNNER_LENGTHS = (250, 300, 350, 400, 450, 500, 550, 600)
RUNNER_CLEARANCE = 13.0
HANDLE_EDGE = 28.5
ADJ_SHELF_PLAY = 1.0  # per side


@dataclass
class Op:
    """A machining operation in a board's flat (u, v) coordinates."""

    kind: str  # hole | pocket | edge_hole
    face: str  # A | B | edge
    u: float
    v: float
    d: float = 0.0
    depth: float = 0.0
    u1: float | None = None  # pocket: opposite corner
    v1: float | None = None
    direction: tuple[float, float] | None = None  # edge_hole: into the board, in (u, v)
    purpose: str = ""
    through: bool = False
    world: Vec3 | None = None  # hole: centre on the surface; pocket: None
    axis: Vec3 | None = None  # hole: unit vector pointing into the board

    def as_dict(self) -> dict[str, Any]:
        d = {k: v for k, v in self.__dict__.items() if v is not None}
        return {k: (round(v, 3) if isinstance(v, float) else v) for k, v in d.items()}


@dataclass
class Part:
    uid: str
    name: str
    group: str  # carcass | shelves | back | plinth | fronts | drawers
    material: str
    profile: list[Pt]
    y0: float
    y1: float
    normal: str | tuple[float, float]
    edges: str = "-"
    notes: list[str] = field(default_factory=list)
    meta: dict[str, Any] = field(default_factory=dict)
    ops: list[Op] = field(default_factory=list)
    cut_id: str = ""

    def __post_init__(self) -> None:
        self.profile = dedupe(self.profile)
        self.frame, self.outline, self.thickness, self.face_lengths = board_frame(
            self.profile, self.y0, self.y1, self.normal
        )

    # ---- geometry -------------------------------------------------------------
    @property
    def size(self) -> tuple[float, float]:
        us = [p[0] for p in self.outline]
        vs = [p[1] for p in self.outline]
        return max(us) - min(us), max(vs) - min(vs)

    @property
    def shaped(self) -> bool:
        if len(self.outline) != 4:
            return True
        return any(
            abs(a[0] - b[0]) > 0.05 and abs(a[1] - b[1]) > 0.05
            for a, b in zip(self.outline, self.outline[1:] + self.outline[:1], strict=False)
        )

    @property
    def area(self) -> float:
        from .geometry import poly_area

        return abs(poly_area(self.outline))

    def local(self, p: Vec3) -> tuple[float, float, float]:
        f = self.frame
        d = (p[0] - f.origin[0], p[1] - f.origin[1], p[2] - f.origin[2])
        dot = lambda a, b: a[0] * b[0] + a[1] * b[1] + a[2] * b[2]  # noqa: E731
        return dot(d, f.U), dot(d, f.V), dot(d, f.N)

    def edge_heights(self) -> tuple[float, float]:
        """For boards in the x-z plane: height of the left and right edge."""
        xs = [p[0] for p in self.outline]
        left, right = min(xs), max(xs)
        hl = max(p[1] for p in self.outline if abs(p[0] - left) < 0.05) - min(p[1] for p in self.outline)
        hr = max(p[1] for p in self.outline if abs(p[0] - right) < 0.05) - min(p[1] for p in self.outline)
        return hl, hr

    # ---- machining ------------------------------------------------------------
    def _conflicts(self, face: str, u: float, v: float, r: float, depth: float, through: bool) -> bool:
        for op in self.ops:
            if op.kind != "hole":
                continue
            if math.hypot(op.u - u, op.v - v) >= op.d / 2 + r + 2:
                continue
            if op.face == face or op.through or through:
                return True
            if op.depth + depth > self.thickness - 2:
                return True
        return False

    def can_drill(self, world: Vec3, axis: Vec3, d: float, depth: float, through: bool = False) -> bool:
        u, v, w = self.local(world)
        face = "A" if w > self.thickness / 2 else "B"
        return not self._conflicts(face, u, v, d / 2, depth, through)

    def drill(
        self, world: Vec3, axis: Vec3, d: float, depth: float, purpose: str, through: bool = False
    ) -> Op:
        u, v, w = self.local(world)
        face = "A" if w > self.thickness / 2 else "B"
        if through:
            depth = self.thickness
        op = Op(
            "hole", face, u, v, d=d, depth=depth, purpose=purpose, through=through, world=world, axis=axis
        )
        self.ops.append(op)
        return op

    def edge_drill(self, world: Vec3, axis_into: Vec3, d: float, depth: float, purpose: str) -> Op:
        u, v, _ = self.local(world)
        f = self.frame
        du = sum(a * b for a, b in zip(axis_into, f.U, strict=False))
        dv = sum(a * b for a, b in zip(axis_into, f.V, strict=False))
        op = Op(
            "edge_hole",
            "edge",
            u,
            v,
            d=d,
            depth=depth,
            direction=(round(du, 4), round(dv, 4)),
            purpose=purpose,
            world=world,
            axis=axis_into,
        )
        self.ops.append(op)
        return op

    def pocket(self, c0: Vec3, c1: Vec3, depth: float, purpose: str) -> Op:
        u0, v0, w0 = self.local(c0)
        u1, v1, _ = self.local(c1)
        face = "A" if w0 > self.thickness / 2 else "B"
        op = Op(
            "pocket",
            face,
            min(u0, u1),
            min(v0, v1),
            depth=depth,
            u1=max(u0, u1),
            v1=max(v0, v1),
            purpose=purpose,
        )
        self.ops.append(op)
        return op

    def as_dict(self) -> dict[str, Any]:
        r = lambda seq: [[round(a, 3) for a in p] for p in seq]  # noqa: E731
        return {
            "uid": self.uid,
            "cut_id": self.cut_id,
            "name": self.name,
            "group": self.group,
            "material": self.material,
            "thickness": round(self.thickness, 3),
            "profile": r(self.profile),
            "y0": round(self.y0, 3),
            "y1": round(self.y1, 3),
            "normal": self.normal if isinstance(self.normal, str) else [round(c, 6) for c in self.normal],
            "frame": {k: [round(c, 6) for c in v] for k, v in self.frame.as_dict().items()},
            "outline": r(self.outline),
            "size": [round(s, 2) for s in self.size],
            "face_lengths": [round(x, 2) for x in self.face_lengths] if self.face_lengths else None,
            "edges": self.edges,
            "notes": self.notes,
            "meta": self.meta,
            "ops": [op.as_dict() for op in self.ops],
        }


@dataclass
class HardwareItem:
    kind: str  # hinge | plate | runner | rail | rail_support | handle | pin | dowel | confirmat | anchor
    name: str
    spec: str
    where: str
    qty: int = 1
    geometry: dict[str, Any] | None = None  # for rendering: rod or box


@dataclass
class Door:
    part: Part
    column: str
    hinge: str
    overlay: str  # full | half | none
    hinge_panel: str | None
    hinge_z: list[float]
    handle: tuple[float, float, float]  # x, z0, z1


@dataclass
class Design:
    spec: Spec
    top: TopLine
    under: OffsetLine
    parts: list[Part]
    hardware: list[HardwareItem]
    doors: list[Door]
    columns: list[dict[str, Any]]
    back_split: list[float]

    def by_uid(self, uid: str) -> Part:
        return next(p for p in self.parts if p.uid == uid)

    def as_dict(self) -> dict[str, Any]:
        s = self.spec
        return {
            "name": s.name,
            "units": "mm",
            "frame": "x right along the wall, y=0 at the wall and negative into the room, z up",
            "width": s.width,
            "depth": s.depth,
            "ceiling": [list(p) for p in s.ceiling],
            "top_line": [[round(a, 3) for a in p] for p in self.top.polyline(0, s.width)],
            "room": s.room,
            "materials": {
                k: {"name": m.name, "thickness": m.thickness, "color": list(m.color)}
                for k, m in s.materials.items()
            },
            "parts": [p.as_dict() for p in self.parts],
            "hardware": [
                {
                    "kind": h.kind,
                    "name": h.name,
                    "spec": h.spec,
                    "where": h.where,
                    "qty": h.qty,
                    "geometry": h.geometry,
                }
                for h in self.hardware
            ],
            "columns": self.columns,
        }


def _kink(top: TopLine, xk: float, t: float) -> Pt:
    """Inner corner of the mitre under top-line break xk for a board of thickness t."""
    m0, m1 = top.slope_at(xk, -1), top.slope_at(xk, 1)
    z = top(xk)
    c0 = z - m0 * xk - t * math.sqrt(1 + m0 * m0)
    c1 = z - m1 * xk - t * math.sqrt(1 + m1 * m1)
    if abs(m0 - m1) < 1e-9:
        return xk, m0 * xk + c0
    x = (c1 - c0) / (m0 - m1)
    return x, m0 * x + c0


def _hinge_count(edge: float) -> int:
    return 2 if edge <= 900 else 3 if edge <= 1600 else 4 if edge <= 2000 else 5


def _spread(a: float, b: float, n: int) -> list[float]:
    return [a] if n == 1 else [a + (b - a) * i / (n - 1) for i in range(n)]


def build_design(spec: Spec) -> Design:
    T, W, D = spec.t, spec.width, spec.depth
    DC, TB, TF = spec.carcass_depth, spec.t_back, spec.t_front
    P, ZB = spec.plinth_height, spec.bottom_top
    g_reb = spec.back_rebate
    gap, gh = spec.door_gap, spec.door_gap / 2
    top = TopLine([(x, z - spec.top_clearance) for x, z in spec.ceiling])
    under = OffsetLine(top, T)
    yF, yB, yI = -DC, 0.0, -TB
    pcs = spec.partition_centers()
    bounds = spec.column_bounds()
    parts: list[Part] = []
    hw: list[HardwareItem] = []

    def add(p: Part) -> Part:
        parts.append(p)
        return p

    # ---------------- carcass ----------------
    left = add(
        Part(
            "side_left",
            "Side, left",
            "carcass",
            "carcass",
            [(0, 0), (T, 0), *reversed(top.polyline(0, T))],
            yF,
            yB,
            (-1.0, 0.0),
            "front",
            ["Floor to ceiling. Scribe to wall and ceiling."],
        )
    )
    right = add(
        Part(
            "side_right",
            "Side, right",
            "carcass",
            "carcass",
            [(W - T, 0), (W, 0), *reversed(top.polyline(W - T, W))],
            yF,
            yB,
            (-1.0, 0.0),
            "front",
        )
    )
    bottom = add(
        Part(
            "bottom",
            "Bottom",
            "carcass",
            "carcass",
            [(T, P), (W - T, P), (W - T, ZB), (T, ZB)],
            yF,
            yB,
            (0.0, 1.0),
            "front",
            [f"Between the sides, top face at {ZB:g}."],
        )
    )

    xs = [T, *top.breaks(T, W - T), W - T]
    tops: list[Part] = []
    nseg = len(xs) - 1
    for i, (xa, xb) in enumerate(zip(xs, xs[1:], strict=False)):
        la = (xa, under(xa)) if i == 0 else _kink(top, xa, T)
        lb = (xb, under(xb)) if i == nseg - 1 else _kink(top, xb, T)
        tx, tz = xb - xa, top(xb) - top(xa)
        ln = math.hypot(tx, tz)
        normal = (-tz / ln, tx / ln)
        name = "Top" if nseg == 1 else f"Top, segment {i + 1}"
        tp = add(
            Part(
                f"top_{i + 1}",
                name,
                "carcass",
                "carcass",
                [la, lb, (xb, top(xb)), (xa, top(xa))],
                yF,
                yB,
                normal,
                "front",
            )
        )
        tp.meta["x_range"] = [xa, xb]
        tops.append(tp)

    def top_at(x: float) -> Part:
        for tp in tops:
            a, b = tp.meta["x_range"]
            if a - EPS <= x <= b + EPS:
                return tp
        return tops[-1]

    partitions: list[Part] = []
    for i, p in enumerate(pcs):
        a, b = p - T / 2, p + T / 2
        prof = [(a, ZB), (b, ZB), *reversed(under.polyline(a, b))]
        partitions.append(
            add(
                Part(
                    f"partition_{i + 1}",
                    f"Partition P{i + 1}",
                    "carcass",
                    "carcass",
                    prof,
                    yF,
                    yI,
                    (-1.0, 0.0),
                    "front",
                )
            )
        )

    def panel_left_of(ci: int) -> Part:
        return left if ci == 0 else partitions[ci - 1]

    def panel_right_of(ci: int) -> Part:
        return right if ci == len(spec.columns) - 1 else partitions[ci]

    def panel_at(x: float) -> Part | None:
        if abs(x) < 0.5:
            return left
        if abs(x - W) < 0.5:
            return right
        for p, part in zip(pcs, partitions, strict=False):
            if abs(x - p) < 0.5:
                return part
        return None

    # ---------------- back panel(s) ----------------
    back_top = OffsetLine(top, T - g_reb) if g_reb > 0 else under
    bx0, bx1, bz0 = T - g_reb, W - T + g_reb, ZB - g_reb
    L_sheet, W_sheet = spec.sheet

    def fits(w: float, h: float) -> bool:
        return (w <= W_sheet and h <= L_sheet) or (w <= L_sheet and h <= W_sheet)

    def piece_h(a: float, b: float) -> float:
        return max(z for _, z in back_top.polyline(a, b)) - bz0

    best: tuple[int, float, tuple[float, ...]] | None = None
    for k in range(0, len(pcs) + 1):
        for combo in itertools.combinations(pcs, k):
            edges = [bx0, *combo, bx1]
            if all(fits(b - a, piece_h(a, b)) for a, b in zip(edges, edges[1:], strict=False)):
                widest = max(b - a for a, b in zip(edges, edges[1:], strict=False))
                if best is None or (k, widest) < (best[0], best[1]):
                    best = (k, widest, combo)
        if best is not None:
            break
    split = list(best[2]) if best else list(pcs)
    edges = [bx0, *split, bx1]
    for i, (a, b) in enumerate(zip(edges, edges[1:], strict=False)):
        prof = [(a, bz0), (b, bz0), *reversed(back_top.polyline(a, b))]
        nm = "Back panel" if len(edges) == 2 else f"Back panel {i + 1}"
        bp = add(Part(f"back_{i + 1}", nm, "back", "back", prof, yI, yB, "y", "-"))
        if len(edges) > 2:
            bp.notes.append("Joints centred on partitions.")
        if g_reb > 0:
            bp.notes.append(f"Sits in a {g_reb:g} deep rebate in sides, top and bottom.")

    if g_reb > 0:
        yr = yI - 0.5
        left.pocket((T, yr, ZB - g_reb), (T, yB, top(T)), g_reb, "back rebate")
        right.pocket((W - T, yr, ZB - g_reb), (W - T, yB, top(W - T)), g_reb, "back rebate")
        bottom.pocket((T, yr, ZB), (W - T, yB, ZB), g_reb, "back rebate")
        for tp in tops:
            la, lb = tp.profile[0], tp.profile[1]
            tp.pocket((la[0], yr, la[1]), (lb[0], yB, lb[1]), g_reb, "back rebate")

    # ---------------- joints ----------------
    def depth_points(y0: float, y1: float) -> list[float]:
        span = y1 - y0
        pts = [y0 + SYS_FRONT, y1 - SYS_FRONT]
        if span > 400:
            pts.insert(1, (y0 + y1) / 2)
        return pts

    def joint(recv: Part, butt: Part, pts: list[Vec3], axis: Vec3, what: str) -> None:
        outer = recv in (left, right)
        for shift in (0.0, 32.0, -32.0, 64.0, -64.0):
            moved = [(p[0], p[1] + shift, p[2]) for p in pts]
            if outer:
                ok = all(recv.can_drill(p, axis, CONFIRMAT["face_d"], 0, through=True) for p in moved)
            else:
                dd = DOWEL["face_depth"] if recv in partitions else DOWEL["face_depth_single"]
                ok = all(recv.can_drill(p, axis, DOWEL["d"], dd) for p in moved)
            if ok:
                break
        else:
            moved = pts
        back_axis = (-axis[0], -axis[1], -axis[2])
        for p in moved:
            if outer:
                recv.drill(p, axis, CONFIRMAT["face_d"], 0, f"confirmat ({what})", through=True)
                butt.edge_drill(
                    p, back_axis, CONFIRMAT["edge_d"], CONFIRMAT["edge_depth"], f"confirmat ({what})"
                )
            else:
                dd = DOWEL["face_depth"] if recv in partitions else DOWEL["face_depth_single"]
                recv.drill(p, axis, DOWEL["d"], dd, f"dowel ({what})")
                butt.edge_drill(p, back_axis, DOWEL["d"], DOWEL["edge_depth"], f"dowel ({what})")

    ys_full = depth_points(yF, yB - g_reb)
    joint(left, bottom, [(T, y, P + T / 2) for y in ys_full], (-1, 0, 0), "bottom")
    joint(right, bottom, [(W - T, y, P + T / 2) for y in ys_full], (1, 0, 0), "bottom")
    joint(left, tops[0], [(T, y, (top(T) + under(T)) / 2) for y in ys_full], (-1, 0, 0), "top")
    joint(right, tops[-1], [(W - T, y, (top(W - T) + under(W - T)) / 2) for y in ys_full], (1, 0, 0), "top")
    for tp_a in tops[:-1]:
        tp_a.notes.append("Mitre joint to the next top segment: glue plus dominos or biscuits.")
    ys_part = depth_points(yF, yI)
    for p, part in zip(pcs, partitions, strict=False):
        joint(bottom, part, [(p, y, ZB) for y in ys_part], (0, 0, -1), "partition")
        tp = top_at(p)
        n = tp.frame.N
        joint(tp, part, [(p, y, under(p)) for y in ys_part], n, "partition")

    # ---------------- columns: shelves, rails, drawers ----------------
    columns_info: list[dict[str, Any]] = []
    adjustable: list[tuple[int, float]] = []
    yc_rail = (yF + yI) / 2
    for ci, col in enumerate(spec.columns):
        a, b = bounds[ci]
        info: dict[str, Any] = {
            "id": col.id,
            "use": col.use,
            "x": [a, b],
            "inner_width": round(b - a, 2),
            "width": col.width,
            "shelves": [],
            "rails": [],
            "drawers": None,
        }
        shelves = list(col.shelves)
        if col.drawers:
            shelves.append(Shelf(col.drawers.top, True, 20.0))
        n_adj = 0
        for s in sorted(shelves, key=lambda s: s.z):
            sa, sb = (a, b) if s.fixed else (a + ADJ_SHELF_PLAY, b - ADJ_SHELF_PLAY)
            is_cover = col.drawers is not None and abs(s.z - col.drawers.top) < 0.5 and s.fixed
            if s.fixed:
                nm = f"Shelf {col.id}, over drawers" if is_cover else f"Shelf {col.id}, fixed at {s.z:g}"
            else:
                nm = f"Shelf {col.id}, adjustable" + (f" ({s.setback:g} set back)" if s.setback != 20 else "")
            sh = add(
                Part(
                    f"shelf_{col.id}_{int(s.z)}",
                    nm,
                    "shelves",
                    "carcass",
                    [(sa, s.z), (sb, s.z), (sb, s.z + T), (sa, s.z + T)],
                    yF + s.setback,
                    yI,
                    (0.0, 1.0),
                    "front",
                )
            )
            sh.meta.update({"column": col.id, "z": s.z, "fixed": s.fixed})
            if s.fixed:
                sh.notes.append(f"Fixed. Underside at {s.z:g}.")
                ys = depth_points(yF + s.setback, yI)
                joint(panel_left_of(ci), sh, [(a, y, s.z + T / 2) for y in ys], (-1, 0, 0), "shelf")
                joint(panel_right_of(ci), sh, [(b, y, s.z + T / 2) for y in ys], (1, 0, 0), "shelf")
            else:
                n_adj += 1
                sh.notes.append(f"Adjustable on shelf pins. Nominal underside {s.z:g}.")
                adjustable.append((ci, s.z))
            info["shelves"].append({"z": s.z, "fixed": s.fixed, "setback": s.setback, "cover": is_cover})
        for r in col.rails:
            hw.append(
                HardwareItem(
                    "rail",
                    "Wardrobe rail",
                    f"Ø{r.diameter:g}, cut to {b - a - 10:.0f}",
                    f"Column {col.id} at {r.z:g}",
                    1,
                    {"type": "rod", "a": [a + 5, yc_rail, r.z], "b": [b - 5, yc_rail, r.z], "d": r.diameter},
                )
            )
            hw.append(
                HardwareItem(
                    "rail_support", "Rail end support", "matching the rail profile", f"Column {col.id}", 2
                )
            )
            info["rails"].append({"z": r.z, "d": r.diameter})
        if col.drawers:
            dr = col.drawers
            n = dr.count
            pitch = (dr.top - ZB) / n
            box_h = max(60.0, pitch - 50)
            runner = max([L for L in RUNNER_LENGTHS if L <= spec.inner_depth - 10] or [RUNNER_LENGTHS[0]])
            td = spec.materials["drawer"].thickness
            tbot = TB
            xa, xb = a + RUNNER_CLEARANCE, b - RUNNER_CLEARANCE
            ys0 = yF + 3
            boxes = []
            for k in range(n):
                z0 = ZB + k * pitch + 20
                tag = f"{col.id}{k + 1}"
                add(
                    Part(
                        f"drawer_{tag}_side_l",
                        f"Drawer box side {col.id}",
                        "drawers",
                        "drawer",
                        [(xa, z0 + tbot), (xa + td, z0 + tbot), (xa + td, z0 + box_h), (xa, z0 + box_h)],
                        ys0,
                        ys0 + runner,
                        (-1.0, 0.0),
                        "top",
                    )
                )
                add(
                    Part(
                        f"drawer_{tag}_side_r",
                        f"Drawer box side {col.id}",
                        "drawers",
                        "drawer",
                        [(xb - td, z0 + tbot), (xb, z0 + tbot), (xb, z0 + box_h), (xb - td, z0 + box_h)],
                        ys0,
                        ys0 + runner,
                        (-1.0, 0.0),
                        "top",
                    )
                )
                for end, (e0, e1) in (
                    ("front", (ys0, ys0 + td)),
                    ("back", (ys0 + runner - td, ys0 + runner)),
                ):
                    add(
                        Part(
                            f"drawer_{tag}_{end}",
                            f"Drawer box front/back {col.id}",
                            "drawers",
                            "drawer",
                            [
                                (xa + td, z0 + tbot),
                                (xb - td, z0 + tbot),
                                (xb - td, z0 + box_h),
                                (xa + td, z0 + box_h),
                            ],
                            e0,
                            e1,
                            "y",
                            "top",
                        )
                    )
                add(
                    Part(
                        f"drawer_{tag}_bottom",
                        f"Drawer box bottom {col.id}",
                        "drawers",
                        "back",
                        [(xa, z0), (xb, z0), (xb, z0 + tbot), (xa, z0 + tbot)],
                        ys0,
                        ys0 + runner,
                        (0.0, 1.0),
                        "-",
                    )
                )
                boxes.append({"z0": z0, "height": box_h, "x": [xa, xb], "depth": runner})
            hw.append(
                HardwareItem(
                    "runner",
                    "Drawer runners (pair)",
                    f"Full extension, soft-close, {runner} mm",
                    f"Column {col.id}",
                    n,
                )
            )
            info["drawers"] = {
                "count": n,
                "top": dr.top,
                "runner": runner,
                "boxes": boxes,
                "box": [round(xb - xa, 1), runner, round(box_h, 1)],
            }
        info["adjustable"] = n_adj
        columns_info.append(info)

    # ---------------- fronts ----------------
    doors: list[Door] = []
    edges_x = [0.0, *pcs, W]
    plate_used: dict[str, list[tuple[str, float]]] = {}
    handle_counts: dict[str, int] = {}
    hinge_full = hinge_half = 0
    for ci, col in enumerate(spec.columns):
        x0, x1 = edges_x[ci], edges_x[ci + 1]
        zb = P
        if col.drawers:
            dr = col.drawers
            ztop = dr.top + T / 2
            fh = (ztop - P - dr.count * gap) / dr.count
            for k in range(dr.count):
                z0 = P + k * (fh + gap) + gh
                fr = add(
                    Part(
                        f"front_{col.id}_drawer{k + 1}",
                        f"Drawer front {col.id}",
                        "fronts",
                        "fronts",
                        [(x0 + gh, z0), (x1 - gh, z0), (x1 - gh, z0 + fh), (x0 + gh, z0 + fh)],
                        -D,
                        -D + TF,
                        "y",
                        "all 4",
                    )
                )
                fr.meta.update({"column": col.id, "kind": "drawer_front"})
                hl = min(200.0, (x1 - x0) * 0.5)
                cx = (x0 + x1) / 2
                hz = z0 + fh - 45
                hw.append(
                    HardwareItem(
                        "handle",
                        f"Bar handle, about {hl:.0f}",
                        "black matt, horizontal",
                        f"Drawer front {col.id}{k + 1}",
                        1,
                        {
                            "type": "box",
                            "min": [cx - hl / 2, -D - 25, hz - 6],
                            "max": [cx + hl / 2, -D, hz + 6],
                        },
                    )
                )
                handle_counts[f"{hl:.0f}"] = handle_counts.get(f"{hl:.0f}", 0) + 1
            zb = ztop
        if col.doors == 0:
            continue
        dw = (x1 - x0) / col.doors
        for k in range(col.doors):
            xa, xb = x0 + k * dw + gh, x0 + (k + 1) * dw - gh
            z0 = zb + gh
            prof = [(xa, z0), (xb, z0), *[(x, z - gh) for x, z in reversed(top.polyline(xa, xb))]]
            suffix = (
                ""
                if col.doors == 1
                else (" left" if k == 0 else " right" if k == col.doors - 1 else f" {k + 1}")
            )
            upper = " upper" if col.drawers else ""
            dp = add(
                Part(
                    f"door_{col.id}{k + 1}",
                    f"Door {col.id}{suffix}{upper}",
                    "fronts",
                    "fronts",
                    prof,
                    -D,
                    -D + TF,
                    "y",
                    "all",
                )
            )
            hinge = col.hinges[k]
            edge_x = (x0 + k * dw) if hinge == "L" else (x0 + (k + 1) * dw)
            panel = panel_at(edge_x)
            overlay = "none" if panel is None else "full" if panel in (left, right) else "half"
            # hinges
            he = (top(xa) - gh - z0) if hinge == "L" else (top(xb) - gh - z0)
            n = _hinge_count(he)
            zs = _spread(z0 + 100, z0 + he - 100, n)
            face_side = 1 if hinge == "L" else -1  # panel face toward the door's column: +x or -x
            if panel is not None:
                used = plate_used.setdefault(panel.uid, [])
                face_key = "+x" if face_side > 0 else "-x"
                lo, hi = z0 + 60, z0 + he - 60

                def clashes(z: float, used=used, face_key=face_key) -> bool:
                    return any(f != face_key and abs(z - uz) < HINGE_STAGGER for f, uz in used)

                placed = []
                for z in zs:
                    for dz in (0.0, HINGE_STAGGER, -HINGE_STAGGER, 2 * HINGE_STAGGER, -2 * HINGE_STAGGER):
                        if lo <= z + dz <= hi and not clashes(z + dz):
                            z += dz
                            break
                    placed.append(z)
                zs = placed
                used.extend((face_key, z) for z in zs)
                px = edge_x + (T / 2 if panel in partitions else 0) * face_side
                if panel is left:
                    px = T
                elif panel is right:
                    px = W - T
                axis_into = (-face_side, 0, 0)
                for z in zs:
                    for dz in (-PLATE["half"], PLATE["half"]):
                        panel.drill(
                            (px, yF + SYS_FRONT, z + dz), axis_into, PLATE["d"], PLATE["depth"], "hinge plate"
                        )
            cup_x = xa + CUP["offset"] if hinge == "L" else xb - CUP["offset"]
            for z in zs:
                dp.drill((cup_x, -D + TF, z), (0, -1, 0), CUP["d"], CUP["depth"], "hinge cup")
            if overlay == "full":
                hinge_full += n
            else:
                hinge_half += n
            # handle
            hx = xb - HANDLE_EDGE if hinge == "L" else xa + HANDLE_EDGE
            free_top = top(hx) - gh
            hlen = 300.0 if he > 1800 else 250.0
            hz0 = max(950.0, z0 + 80)
            if hz0 + hlen > free_top - 80:
                hz0 = free_top - 80 - hlen
            if hz0 < z0 + 80:
                hlen = max(96.0, free_top - z0 - 160)
                hz0 = z0 + 80
            hw.append(
                HardwareItem(
                    "handle",
                    f"Bar handle, about {hlen:.0f}",
                    "black matt, vertical",
                    dp.name,
                    1,
                    {"type": "box", "min": [hx - 6, -D - 25, hz0], "max": [hx + 6, -D, hz0 + hlen]},
                )
            )
            handle_counts[f"{hlen:.0f}"] = handle_counts.get(f"{hlen:.0f}", 0) + 1
            dp.meta.update(
                {
                    "column": col.id,
                    "kind": "door",
                    "hinge": hinge,
                    "overlay": overlay,
                    "hinge_panel": panel.name if panel else None,
                    "hinges": n,
                    "hinge_z": [round(z, 1) for z in zs],
                    "handle": [hx, hz0, hz0 + hlen],
                }
            )
            note = f"Hinged {'left' if hinge == 'L' else 'right'}"
            if panel is not None:
                where = (
                    "the left side"
                    if panel is left
                    else "the right side"
                    if panel is right
                    else panel.name.replace("Partition ", "partition ")
                )
                note += f" on {where}, {overlay} overlay"
            dp.notes.append(f"{note}. {n} hinges.")
            doors.append(
                Door(dp, col.id, hinge, overlay, panel.uid if panel else None, zs, (hx, hz0, hz0 + hlen))
            )

    # shelf pins last, so they skip positions taken by dowels and hinge plates
    pins_total = 0
    for ci, z in adjustable:
        a, b = bounds[ci]
        for panel, x, axis in ((panel_left_of(ci), a, (-1, 0, 0)), (panel_right_of(ci), b, (1, 0, 0))):
            for k in range(-PIN["rows"], PIN["rows"] + 1):
                zc = z - 6 + PIN["pitch"] * k
                if zc < ZB + 30 or zc > under(x) - 40:
                    continue
                for y in (yF + SYS_FRONT, yI - SYS_FRONT):
                    if panel.can_drill((x, y, zc), axis, PIN["d"], PIN["depth"]):
                        panel.drill((x, y, zc), axis, PIN["d"], PIN["depth"], "shelf pin")
        pins_total += 4

    # ---------------- plinth ----------------
    yp = yF + spec.plinth_setback
    if P > 0:
        add(
            Part(
                "plinth_front",
                "Plinth front",
                "plinth",
                "fronts",
                [(T, 0), (W - T, 0), (W - T, P), (T, P)],
                yp,
                yp + T,
                "y",
                "top",
                [f"Set back {spec.plinth_setback:g} from the carcass front."],
            )
        )
        add(
            Part(
                "plinth_rear",
                "Plinth rear rail",
                "plinth",
                "carcass",
                [(T, 0), (W - T, 0), (W - T, P), (T, P)],
                -T,
                0,
                "y",
                "-",
                ["Flush with the back."],
            )
        )
        for i, p in enumerate(pcs):
            add(
                Part(
                    f"plinth_bearer_{i + 1}",
                    "Plinth bearer",
                    "plinth",
                    "carcass",
                    [(p - T / 2, 0), (p + T / 2, 0), (p + T / 2, P), (p - T / 2, P)],
                    yp + T,
                    -T,
                    (-1.0, 0.0),
                    "-",
                    ["Under a partition."],
                )
            )

    # ---------------- bevel / mitre notes ----------------
    for part in parts:
        if part.face_lengths and abs(part.face_lengths[0] - part.face_lengths[1]) > 0.5:
            angs = _end_angles(part)
            if angs:
                part.notes.append(
                    "Ends cut "
                    + ", ".join(f"{a:.1f}°" for a in angs)
                    + f" (long point {max(part.face_lengths):.0f}, short point "
                    f"{min(part.face_lengths):.0f})."
                )
        if part.normal == "y" and part.shaped:
            part.notes.append(f"Shaped: sloped edge at {_slope_deg(top):.1f}°, see drawing.")

    # ---------------- hardware summary ----------------
    if hinge_full:
        hw.append(
            HardwareItem(
                "hinge",
                "Concealed hinge, full overlay",
                "35 mm cup, 110°, soft-close, with plate",
                "Doors on the outer sides",
                hinge_full,
            )
        )
    if hinge_half:
        hw.append(
            HardwareItem(
                "hinge",
                "Concealed hinge, half overlay",
                "35 mm cup, 110°, soft-close, with plate",
                "Doors on partitions",
                hinge_half,
            )
        )
    if pins_total:
        hw.append(HardwareItem("pin", "Shelf pins", f"Ø{PIN['d']:g} mm", "Adjustable shelves", pins_total))
    n_dowel = sum(1 for p in parts for op in p.ops if op.kind == "hole" and op.purpose.startswith("dowel"))
    n_conf = sum(1 for p in parts for op in p.ops if op.kind == "hole" and op.purpose.startswith("confirmat"))
    if n_dowel:
        hw.append(HardwareItem("dowel", "Dowels", "Ø8 × 35, glued", "Partitions and fixed shelves", n_dowel))
    if n_conf:
        hw.append(HardwareItem("confirmat", "Confirmat screws", "7 × 50", "Through the outer sides", n_conf))
    hw.append(
        HardwareItem(
            "anchor",
            "Wall anchor bracket",
            "anti-tip, fixings to suit the wall",
            "Under the top board",
            max(2, len(spec.columns) - 1),
        )
    )

    return Design(spec, top, under, parts, hw, doors, columns_info, split)


def _slope_deg(top: TopLine) -> float:
    angs = [
        abs(math.degrees(math.atan2(z1 - z0, x1 - x0)))
        for (x0, z0), (x1, z1) in zip(top.pts, top.pts[1:], strict=False)
    ]
    return max(angs) if angs else 0.0


def _end_angles(part: Part) -> list[float]:
    """Angles (from square) of the profile edges that cross the board thickness."""
    f = part.frame
    out = []
    prof = part.profile
    for p, q in zip(prof, prof[1:] + prof[:1], strict=False):
        du = (q[0] - p[0]) * f.U[0] + (q[1] - p[1]) * f.U[2]
        dw = (q[0] - p[0]) * f.N[0] + (q[1] - p[1]) * f.N[2]
        if abs(dw) > part.thickness * 0.5:  # crosses the thickness
            ang = math.degrees(math.atan2(abs(du), abs(dw)))
            if ang > 0.2:
                out.append(ang)
    return out
