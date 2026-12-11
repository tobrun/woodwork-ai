"""Geometry helpers: the carcass top line, the underside of the top board, and
board frames that map flat (CNC) coordinates to world coordinates.

World frame: x along the wall to the right, y = 0 at the wall and negative
towards the room (so the front faces -y, as in Blender's front view), z up.
"""

from __future__ import annotations

import math
from dataclasses import dataclass

EPS = 1e-6
Pt = tuple[float, float]
Vec3 = tuple[float, float, float]


class TopLine:
    """Piecewise-linear line z(x). Flat beyond its first and last points."""

    def __init__(self, points: list[Pt]):
        self.pts = sorted(points)

    def __call__(self, x: float) -> float:
        p = self.pts
        if x <= p[0][0]:
            return p[0][1]
        if x >= p[-1][0]:
            return p[-1][1]
        for (x0, z0), (x1, z1) in zip(p, p[1:], strict=False):
            if x0 <= x <= x1:
                return z0 + (z1 - z0) * (x - x0) / (x1 - x0)
        raise AssertionError("unreachable")

    def breaks(self, a: float, b: float) -> list[float]:
        """Interior break points strictly between a and b."""
        return [x for x, _ in self.pts if a + EPS < x < b - EPS]

    def slope_at(self, x: float, side: int = 1) -> float:
        """dz/dx just right (side=1) or left (side=-1) of x."""
        d = 1e-3 * side
        return (self(x + d) - self(x)) / d

    def polyline(self, a: float, b: float) -> list[Pt]:
        return [(a, self(a)), *[(x, self(x)) for x in self.breaks(a, b)], (b, self(b))]


class OffsetLine:
    """The line `thickness` below a TopLine, measured perpendicular to each segment.

    This is the underside of a top board made of mitred segments: on a slope the
    vertical thickness is t / cos(angle). Kinks fall where neighbouring offset
    segments intersect (the inner corner of each mitre).
    """

    def __init__(self, top: TopLine, thickness: float):
        self.top = top
        pts = top.pts
        # extend with flat run-outs so every x has a segment
        ext = [(pts[0][0] - 1e5, pts[0][1]), *pts, (pts[-1][0] + 1e5, pts[-1][1])]
        lines = []  # (m, c) for z = m x + c, offset down
        for (x0, z0), (x1, z1) in zip(ext, ext[1:], strict=False):
            m = (z1 - z0) / (x1 - x0)
            c = z0 - m * x0 - thickness * math.sqrt(1 + m * m)
            lines.append((m, c))
        kinks = []
        for (m0, c0), (m1, c1) in zip(lines, lines[1:], strict=False):
            if abs(m0 - m1) < 1e-12:
                continue
            x = (c1 - c0) / (m0 - m1)
            kinks.append((x, m0 * x + c0))
        self.pts = [
            (ext[0][0], lines[0][0] * ext[0][0] + lines[0][1]),
            *kinks,
            (ext[-1][0], lines[-1][0] * ext[-1][0] + lines[-1][1]),
        ]
        self.line = TopLine(self.pts)

    def __call__(self, x: float) -> float:
        return self.line(x)

    def polyline(self, a: float, b: float) -> list[Pt]:
        return self.line.polyline(a, b)


def poly_area(pts: list[Pt]) -> float:
    s = 0.0
    for (x0, y0), (x1, y1) in zip(pts, pts[1:] + pts[:1], strict=False):
        s += x0 * y1 - x1 * y0
    return s / 2


def ccw(pts: list[Pt]) -> list[Pt]:
    return pts if poly_area(pts) > 0 else list(reversed(pts))


def dedupe(pts: list[Pt], tol: float = 0.01) -> list[Pt]:
    out: list[Pt] = []
    for p in pts:
        if not out or abs(p[0] - out[-1][0]) > tol or abs(p[1] - out[-1][1]) > tol:
            out.append(p)
    if len(out) > 1 and abs(out[0][0] - out[-1][0]) <= tol and abs(out[0][1] - out[-1][1]) <= tol:
        out.pop()
    return out


def add(a: Vec3, b: Vec3) -> Vec3:
    return (a[0] + b[0], a[1] + b[1], a[2] + b[2])


def scale(a: Vec3, s: float) -> Vec3:
    return (a[0] * s, a[1] * s, a[2] * s)


@dataclass(frozen=True)
class Frame:
    """Board frame. world = origin + u*U + v*V + w*N, with w in [0, thickness].

    Face "A" is the +N face (w = thickness), face "B" the -N face (w = 0).
    """

    origin: Vec3
    U: Vec3
    V: Vec3
    N: Vec3

    def world(self, u: float, v: float, w: float) -> Vec3:
        return add(add(add(self.origin, scale(self.U, u)), scale(self.V, v)), scale(self.N, w))

    def as_dict(self) -> dict:
        return {"origin": self.origin, "U": self.U, "V": self.V, "N": self.N}


def board_frame(profile: list[Pt], y0: float, y1: float, normal: str | Pt):
    """Frame and flat outline for a board given as an x-z profile extruded over y0..y1.

    normal: "y" for boards lying in the x-z plane (doors, back panels), otherwise
    a unit vector (nx, nz) in the x-z plane, e.g. (1, 0) for side panels,
    (0, 1) for shelves, or the slope normal for a sloped top segment.

    Returns (frame, outline_uv, thickness, face_lengths) where face_lengths are
    the board lengths measured on face B and face A (they differ on bevelled or
    mitred ends).
    """
    if normal == "y":
        xmin = min(p[0] for p in profile)
        zmin = min(p[1] for p in profile)
        frame = Frame((xmin, y1, zmin), (1.0, 0.0, 0.0), (0.0, 0.0, 1.0), (0.0, -1.0, 0.0))
        outline = ccw([(x - xmin, z - zmin) for x, z in profile])
        return frame, outline, y1 - y0, None
    nx, nz = normal  # type: ignore[misc]
    ln = math.hypot(nx, nz)
    nx, nz = nx / ln, nz / ln
    ux, uz = nz, -nx  # in-plane direction; (U, V=+y, N) is right handed
    us = [x * ux + z * uz for x, z in profile]
    ws = [x * nx + z * nz for x, z in profile]
    umin, wmin = min(us), min(ws)
    thickness = max(ws) - wmin
    origin = (umin * ux + wmin * nx, y0, umin * uz + wmin * nz)
    frame = Frame(origin, (ux, 0.0, uz), (0.0, 1.0, 0.0), (nx, 0.0, nz))
    length = max(us) - umin
    outline = [(0.0, 0.0), (length, 0.0), (length, y1 - y0), (0.0, y1 - y0)]

    def face_len(target: float) -> float:
        sel = [u for u, w in zip(us, ws, strict=False) if abs(w - target) < 0.05]
        return (max(sel) - min(sel)) if len(sel) >= 2 else length

    return frame, outline, thickness, (face_len(wmin), face_len(wmin + thickness))
