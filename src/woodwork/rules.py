"""Design rules: carpentry checks run on every design before it is shown or built.

Each finding has a severity:
  error   - the design cannot be built or will not work (fix before showing it)
  warning - it works, but a carpenter would push back
  info    - something to tell the client or verify on site
"""

from __future__ import annotations

from dataclasses import dataclass

from .parts import Design

MIN_HANGER_DEPTH = 520
RAIL_HOOK_CLEARANCE = 40
MAX_DOOR_WIDTH = 600
MIN_DOOR_WIDTH = 250
MAX_SHELF_SPAN_18 = 900
MIN_SHELF_GAP = 150


@dataclass(frozen=True)
class Finding:
    severity: str
    code: str
    message: str

    def as_dict(self) -> dict:
        return {"severity": self.severity, "code": self.code, "message": self.message}


def check(design: Design) -> list[Finding]:
    s = design.spec
    top, under = design.top, design.under
    out: list[Finding] = []

    def f(sev: str, code: str, msg: str) -> None:
        out.append(Finding(sev, code, msg))

    if s.ceiling_estimated:
        f(
            "info",
            "ceiling-estimated",
            "Ceiling heights are estimates. Measure them on site before anything is cut.",
        )
    if s.top_clearance < 10:
        f(
            "info",
            "scribe",
            "The carcass runs right up to the ceiling. Build 15-20 short and close the gap with a scribed filler.",
        )

    # doors -----------------------------------------------------------------
    for d in design.doors:
        p = d.part
        xs = [pt[0] for pt in p.profile]
        xa, xb = min(xs), max(xs)
        width = xb - xa
        hinge_x, free_x = (xa, xb) if d.hinge == "L" else (xb, xa)
        if top(free_x) > top(hinge_x) + 1:
            f(
                "error",
                "hinge-low-side",
                f"{p.name} hinges on its low side. The tall free edge swings towards the lower ceiling and hits it."
                f" Hinge it on the {'right' if d.hinge == 'L' else 'left'}.",
            )
        if d.overlay == "none":
            f(
                "error",
                "hinge-no-panel",
                f"{p.name} hinges on an edge with no side panel or partition behind it.",
            )
        if width > MAX_DOOR_WIDTH:
            f(
                "warning",
                "door-wide",
                f"{p.name} is {width:.0f} wide. Doors over {MAX_DOOR_WIDTH} sag; use two doors.",
            )
        if width < MIN_DOOR_WIDTH:
            f("warning", "door-narrow", f"{p.name} is only {width:.0f} wide.")

    # columns -----------------------------------------------------------------
    for col, info in zip(s.columns, design.columns, strict=False):
        a, b = info["x"]
        iw = b - a
        if iw < 200:
            f("warning", "column-narrow", f"Column {col.id} is only {iw:.0f} wide inside.")
        if iw > MAX_SHELF_SPAN_18 and info["shelves"]:
            f(
                "warning",
                "shelf-span",
                f"Shelves in column {col.id} span {iw:.0f}. Above {MAX_SHELF_SPAN_18} "
                f"18 mm boards sag; add a partition or use a thicker shelf.",
            )
        limit = min(under(a), under(b))
        levels: list[tuple[float, float]] = [(s.plinth_height, s.bottom_top)]  # (underside, top face)
        for sh in info["shelves"]:
            if sh["z"] + s.t > limit - 30:
                f(
                    "error",
                    "shelf-above-top",
                    f"Shelf at {sh['z']:g} in column {col.id} does not fit under the top (room up to {limit:.0f}).",
                )
            levels.append((sh["z"], sh["z"] + s.t))
        if col.drawers and any(abs(sh.z - col.drawers.top) < 5 for sh in col.shelves):
            f(
                "error",
                "duplicate-cover-shelf",
                f"Column {col.id} lists a shelf at the drawer top {col.drawers.top:g}; the drawer block adds it.",
            )
        levels.sort()
        for (_, t0), (u1, _) in zip(levels, levels[1:], strict=False):
            if 0 < u1 - t0 < MIN_SHELF_GAP and not (col.drawers and t0 < col.drawers.top):
                f(
                    "warning",
                    "shelf-gap",
                    f"Column {col.id}: only {u1 - t0:.0f} clear between levels at {t0:g} and {u1:g}.",
                )
        for r in info["rails"]:
            if s.inner_depth < MIN_HANGER_DEPTH:
                f(
                    "warning",
                    "hanger-depth",
                    f"Column {col.id}: inner depth {s.inner_depth:.0f} is tight for hangers (need about {MIN_HANGER_DEPTH}).",
                )
            above = [u for u, _ in levels if u > r["z"]]
            ceiling_room = min(under(a), under(b))
            room_above = (min(above) if above else ceiling_room) - (r["z"] + r["d"] / 2)
            if room_above < RAIL_HOOK_CLEARANCE:
                f(
                    "error",
                    "rail-clearance",
                    f"Rail at {r['z']:g} in column {col.id} has {room_above:.0f} above it. Hanger hooks need "
                    f"{RAIL_HOOK_CLEARANCE}.",
                )
            below = [t for _, t in levels if t < r["z"]]
            drop = r["z"] - (max(below) if below else s.bottom_top)
            if drop < 700:
                f(
                    "warning",
                    "rail-drop",
                    f"Rail at {r['z']:g} in column {col.id} leaves only {drop:.0f} hanging space.",
                )
        if info["drawers"]:
            dr = info["drawers"]
            fh = (dr["top"] + s.t / 2 - s.plinth_height - dr["count"] * s.door_gap) / dr["count"]
            if fh < 100:
                f("error", "drawer-front-low", f"Column {col.id}: drawer fronts are only {fh:.0f} high.")
            if dr["box"][2] < 60:
                f(
                    "error",
                    "drawer-box-low",
                    f"Column {col.id}: drawer boxes are only {dr['box'][2]:.0f} high.",
                )

    # parts fit the sheet --------------------------------------------------------
    L, W = s.sheet
    for p in design.parts:
        a, b = p.size
        if not ((a <= L and b <= W) or (a <= W and b <= L)):
            f("error", "part-too-big", f"{p.name} ({a:.0f} × {b:.0f}) does not fit a {L:g} × {W:g} sheet.")

    # overall -------------------------------------------------------------------
    if s.depth < 550 and any(c.rails for c in s.columns):
        f(
            "warning",
            "depth-hangers",
            f"Total depth {s.depth:g} is shallow for hanging clothes (550-600 is usual).",
        )
    low = min(z for _, z in s.ceiling)
    if low - s.top_clearance < s.bottom_top + 300:
        f("error", "too-low", "The ceiling is too low at the low end for a usable carcass.")
    return out


def has_errors(findings: list[Finding]) -> bool:
    return any(x.severity == "error" for x in findings)
