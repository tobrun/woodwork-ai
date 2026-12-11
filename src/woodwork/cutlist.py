"""Cut list: group identical parts, assign cut IDs, estimate sheets and edge banding."""

from __future__ import annotations

import csv
import io
import math
from dataclasses import dataclass, field

from .parts import Design, Part

GROUP_PREFIX = {"carcass": "C", "shelves": "S", "back": "B", "plinth": "K", "fronts": "F", "drawers": "X"}
GROUP_TITLE = {
    "carcass": "Carcass",
    "shelves": "Shelves",
    "back": "Back",
    "plinth": "Plinth",
    "fronts": "Fronts",
    "drawers": "Drawer boxes",
}
GROUP_ORDER = ["carcass", "shelves", "back", "plinth", "fronts", "drawers"]
WASTE = 1.30
BANDING_EXTRA = 1.15


@dataclass
class CutRow:
    cut_id: str
    name: str
    group: str
    material: str
    thickness: float
    length: float
    width: float
    qty: int
    edges: str
    notes: list[str]
    shaped: bool
    parts: list[Part] = field(default_factory=list)

    @property
    def size_label(self) -> str:
        p = self.parts[0]
        if p.normal == "y" and p.shaped:
            hl, hr = p.edge_heights()
            return f"{max(hl, hr):.0f} / {min(hl, hr):.0f}"
        return f"{self.length:.0f}"


def _key(p: Part) -> tuple:
    outline = tuple((round(u), round(v)) for u, v in p.outline)
    return (p.group, p.name, p.material, round(p.thickness, 1), outline)


def assign_cut_ids(design: Design) -> list[CutRow]:
    rows: dict[tuple, CutRow] = {}
    counters: dict[str, int] = {}
    ordered = sorted(design.parts, key=lambda p: GROUP_ORDER.index(p.group))
    for p in ordered:
        k = _key(p)
        if k not in rows:
            counters[p.group] = counters.get(p.group, 0) + 1
            a, b = p.size
            length, width = max(a, b), min(a, b)
            if p.normal == "y" and p.group in ("fronts", "back"):
                width, length = a, b  # width across, length = height for fronts and backs
            rows[k] = CutRow(
                f"{GROUP_PREFIX[p.group]}{counters[p.group]:02d}",
                p.name,
                p.group,
                p.material,
                p.thickness,
                length,
                width,
                0,
                p.edges,
                list(p.notes),
                p.shaped,
            )
        row = rows[k]
        row.qty += 1
        row.parts.append(p)
        p.cut_id = row.cut_id
    return list(rows.values())


def edge_length(p: Part) -> float:
    """Banded edge length in mm, from the part's edge spec."""
    a, b = p.size
    if p.edges == "-":
        return 0.0
    if p.edges.startswith("all"):
        pts = p.outline
        return sum(math.dist(q, r) for q, r in zip(pts, pts[1:] + pts[:1], strict=False))
    # Frames: vertical panels have u = height, v = depth from the front; horizontal
    # boards and boards in the x-z plane have u along x. So the front edge is always u.
    if p.edges == "front":
        return a
    if p.edges == "top":
        return b if p.normal == (-1.0, 0.0) else a
    return 0.0


def quantities(design: Design, rows: list[CutRow]) -> dict:
    s = design.spec
    sheet_area = s.sheet[0] * s.sheet[1] / 1e6
    by_mat: dict[str, dict] = {}
    for p in design.parts:
        m = by_mat.setdefault(p.material, {"area": 0.0, "edge": 0.0})
        m["area"] += p.area / 1e6
        m["edge"] += edge_length(p) / 1000
    out = {}
    for k, m in by_mat.items():
        mat = s.materials[k]
        out[k] = {
            "name": mat.name,
            "area_m2": round(m["area"], 2),
            "sheets": max(1, math.ceil(m["area"] * WASTE / sheet_area)),
            "edge_m": math.ceil(m["edge"] * BANDING_EXTRA) if m["edge"] else 0,
        }
    return out


def to_csv(rows: list[CutRow], design: Design) -> str:
    buf = io.StringIO()
    w = csv.writer(buf)
    w.writerow(["id", "part", "qty", "length_mm", "width_mm", "thickness_mm", "material", "edges", "notes"])
    for r in rows:
        w.writerow(
            [
                r.cut_id,
                r.name,
                r.qty,
                f"{r.length:.1f}",
                f"{r.width:.1f}",
                f"{r.thickness:g}",
                design.spec.materials[r.material].name,
                r.edges,
                " ".join(r.notes),
            ]
        )
    return buf.getvalue()
