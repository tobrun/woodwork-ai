"""Minimal DXF (R12, ASCII) writer for per-panel CNC files.

Layer convention (see docs/cnc-conventions.md):
  OUTLINE                         panel contour, cut through
  A_DRILL_D{d}_Z{depth}           holes drilled from face A
  B_DRILL_D{d}_Z{depth}           holes drilled from face B (drawn as seen from face A)
  A_POCKET_Z{depth} / B_POCKET... pockets and rebates
  EDGE_DRILL_D{d}_Z{depth}        horizontal holes into an edge: a short line from the
                                  entry point in the drilling direction, length = depth
Through holes use Z = thickness. Coordinates are mm in the panel's flat (u, v) frame.
"""

from __future__ import annotations

from .parts import Part


def _fmt(x: float) -> str:
    s = f"{x:.3f}".rstrip("0").rstrip(".")
    return s if s not in ("-0", "") else "0"


class DXF:
    def __init__(self) -> None:
        self.entities: list[str] = []
        self.layers: set[str] = set()

    def _add(self, *pairs: tuple[int, object]) -> None:
        for code, val in pairs:
            self.entities.append(f"{code}\n{_fmt(val) if isinstance(val, float) else val}")

    def line(self, layer: str, a: tuple[float, float], b: tuple[float, float]) -> None:
        self.layers.add(layer)
        self._add(
            (0, "LINE"), (8, layer), (10, a[0]), (20, a[1]), (30, 0.0), (11, b[0]), (21, b[1]), (31, 0.0)
        )

    def circle(self, layer: str, c: tuple[float, float], r: float) -> None:
        self.layers.add(layer)
        self._add((0, "CIRCLE"), (8, layer), (10, c[0]), (20, c[1]), (30, 0.0), (40, r))

    def polyline(self, layer: str, pts: list[tuple[float, float]], closed: bool = True) -> None:
        self.layers.add(layer)
        self._add(
            (0, "POLYLINE"), (8, layer), (66, 1), (10, 0.0), (20, 0.0), (30, 0.0), (70, 1 if closed else 0)
        )
        for x, y in pts:
            self._add((0, "VERTEX"), (8, layer), (10, x), (20, y), (30, 0.0))
        self._add((0, "SEQEND"), (8, layer))

    def text(self, layer: str, at: tuple[float, float], h: float, s: str) -> None:
        self.layers.add(layer)
        self._add((0, "TEXT"), (8, layer), (10, at[0]), (20, at[1]), (30, 0.0), (40, h), (1, s))

    def render(self) -> str:
        head = [
            "0",
            "SECTION",
            "2",
            "HEADER",
            "9",
            "$ACADVER",
            "1",
            "AC1009",
            "9",
            "$INSUNITS",
            "70",
            "4",
            "0",
            "ENDSEC",
            "0",
            "SECTION",
            "2",
            "TABLES",
            "0",
            "TABLE",
            "2",
            "LAYER",
            "70",
            str(len(self.layers)),
        ]
        for name in sorted(self.layers):
            head += ["0", "LAYER", "2", name, "70", "0", "62", "7", "6", "CONTINUOUS"]
        head += ["0", "ENDTAB", "0", "ENDSEC", "0", "SECTION", "2", "ENTITIES"]
        return "\n".join(head + self.entities + ["0", "ENDSEC", "0", "EOF"]) + "\n"


def part_dxf(part: Part, label: bool = True) -> str:
    d = DXF()
    d.polyline("OUTLINE", [(float(u), float(v)) for u, v in part.outline])
    t = part.thickness
    for op in part.ops:
        if op.kind == "hole":
            z = t if op.through else op.depth
            d.circle(f"{op.face}_DRILL_D{_fmt(op.d)}_Z{_fmt(z)}", (op.u, op.v), op.d / 2)
        elif op.kind == "pocket":
            assert op.u1 is not None and op.v1 is not None
            d.polyline(
                f"{op.face}_POCKET_Z{_fmt(op.depth)}",
                [(op.u, op.v), (op.u1, op.v), (op.u1, op.v1), (op.u, op.v1)],
            )
        elif op.kind == "edge_hole":
            du, dv = op.direction or (0.0, 0.0)
            d.line(
                f"EDGE_DRILL_D{_fmt(op.d)}_Z{_fmt(op.depth)}",
                (op.u, op.v),
                (op.u + du * op.depth, op.v + dv * op.depth),
            )
    if label:
        a, b = part.size
        d.text("LABEL", (10.0, 10.0), min(20.0, b / 10), f"{part.cut_id} {part.name} t={_fmt(t)}")
    return d.render()
