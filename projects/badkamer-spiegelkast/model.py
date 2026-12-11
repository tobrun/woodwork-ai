"""Bathroom vanity with a mirror cabinet under a sloped roof.

Request this was written from: "maak een nieuwe ontwerp voor een badkamer meubel
spiegelkast", with a hand sketch of the wall (see brief.md and photos/schets.jpg).

Decisions:
- Wall-hung vanity, x 100 to 1775 (10 cm off the door opening, up to the bath), 500 deep,
  worktop at 780. Two vessel bowls, two drawers under each.
- Carcass and fronts in 18 moisture-resistant MDF, lacquered. Worktop 27 solid oak.
  Drawer boxes 15 birch plywood with an 8 bottom in a groove.
- No back on the vanity: it hangs on rails screwed to the wall. The left top rail stops
  short of the pipes (supply x 715, drain x 890), the partition is cut away at the back so
  the plumbing of the right bowl can cross behind the drawers.
- The top drawers have a U-shaped cutout around the trap.
- Mirror cabinet as wide as the vanity (x 100 to 1775), so it is centred on it, 150 deep,
  carcass from 1200 to 2000, following the roof with 20 clearance. The switches (centre at
  1100) stay free between the bowl and the mirror.
  Four mirror doors without handles: they hang 20 below the carcass
  as a finger grip. The sloped door hinges on its high side.
- The light point (x 840, z 1950) comes out inside the mirror cabinet, above the hanging
  rail, through a hole in the back.
- Joinery: O8 dowels in the 18 boards, O6 dowels in the drawer boxes. The mitred joints of
  the sloped top are glued and screwed by hand.

Run:  uv run woodwork fc projects/badkamer-spiegelkast/model.py -o projects/badkamer-spiegelkast/out
Frame: x along the wall from the edge of the door opening, y = 0 at the wall and negative
into the room, z up from the floor. mm.
"""

import math
import os
import sys

sys.path.insert(0, os.environ["WOODWORK_SRC"])

from woodwork.fc import Model, Panel, spread  # noqa: E402
from woodwork.fc import dowel as fc_dowel  # noqa: E402

# --- site (measured, see brief.md) -------------------------------------------------
WALL_LEN = 2575.0  # door opening to the corner with the knee wall
KNEE_H = 765.0  # knee wall height in that corner
ROOF_DEG = 45.4  # roof pitch (135.4 degrees between knee wall and roof)
BATH_W = 800.0
LIGHT_X, LIGHT_Z = 840.0, 1950.0
CEILING = 2700.0
SUPPLY_X, SUPPLY_Z = WALL_LEN - 1860.0, 700.0
WASTE_X, WASTE_Z = WALL_LEN - 1685.0, 650.0
SWITCH_BOX = (135.0, 350.0, 1055.0, 1145.0)  # x0, x1, z0, z1: centre at 1100 (given), x from the photo
BOWL_D = 380.0  # assumed vessel bowl
ROOF_TAN = math.tan(math.radians(ROOF_DEG))
ROOF_COS = math.cos(math.radians(ROOF_DEG))
ROOF_SIN = math.sin(math.radians(ROOF_DEG))


def roof(x: float) -> float:
    """Height of the roof plane at x."""
    return KNEE_H + (WALL_LEN - x) * ROOF_TAN


# --- materials -----------------------------------------------------------------------
T = 18.0
MDF = "18 MR MDF, lacquered"
OAK = "27 solid oak, grain along the length"
PLY = "15 birch plywood"
PLY8 = "8 birch plywood"
BACK = "8 MR MDF, lacquered"
MIRROR = "4 mirror, polished edges"
BOX_T, BOX_BOTTOM_T, BACK_T, MIRROR_T, TOP_T = 15.0, 8.0, 8.0, 4.0, 27.0

# --- machining -------------------------------------------------------------------------
DOWEL = (8.0, 12.0, 25.0)  # diameter, depth in a face, depth in an edge
DOWEL_BOX = (6.0, 10.0, 20.0)
ROW = 37.0  # 32 mm system: row distance from the front edge
PIN_D, PIN_DEPTH, PITCH = 5.0, 8.0, 32.0
CUP_D, CUP_DEPTH, CUP_EDGE = 35.0, 13.0, 22.5
PLATE_D, PLATE_DEPTH = 5.0, 10.0
GAP = 3.0  # between neighbouring fronts
FRONT_GAP = 2.0  # between carcass and the back of a front

# --- vanity ----------------------------------------------------------------------------
VX0 = 100.0
VX1 = WALL_LEN - BATH_W  # 1775, against the bath
VD = 500.0  # overall depth, front of the drawer fronts
V_TOP = 780.0  # top of the worktop
VC_TOP = V_TOP - TOP_T  # top of the carcass
VC_H = 453.0  # carcass height
VC_BOT = VC_TOP - VC_H  # underside of the carcass
VY_FRONT = -(VD - T - FRONT_GAP)  # front edge of the carcass
VC_D = -VY_FRONT  # carcass depth
V_MID = (VX0 + VX1) / 2  # centre of the partition
COLS = ((VX0 + T, V_MID - T / 2), (V_MID + T / 2, VX1 - T))  # inner x range per column
RAIL_H = 120.0  # wall rails
STRETCH_W = 80.0  # flat front stretcher under the worktop
LEFT_RAIL_END = 560.0  # the left top rail stops here, clear of the pipes
NOTCH_D = 100.0  # partition cut away at the back, above the bottom rail
BOWL_Y = -280.0  # centre of the bowls
TAP_Y = -55.0
WASTE_D, TAP_D = 45.0, 35.0

# --- drawers ---------------------------------------------------------------------------
RUNNER = 350.0  # runner and box length
RUNNER_CLEAR = 12.75  # per side, side-mounted full-extension runners
FRONT_H = (VC_H - GAP) / 2
FRONT_W = (VX1 - VX0 - GAP) / 2
BOX_Y0 = VY_FRONT - FRONT_GAP  # box front face, against the drawer front
BOX_Y1 = BOX_Y0 + RUNNER
BOX_H_LOW, BOX_H_UP = 180.0, 160.0
GROOVE_UP, GROOVE_DEPTH, GROOVE_SLACK = 10.0, 6.0, 0.5
TRAP_W = 180.0  # clear width of the cutout around the trap
TRAP_FRONT = BOWL_Y - 75.0  # front of the cutout
HANDLE_SPACING, HANDLE_DROP = 192.0, 45.0

# --- mirror cabinet ----------------------------------------------------------------------
MX0 = VX0  # same width as the vanity, so the mirror is centred on it
MX1 = VX1
MZ0, MZ1 = 1200.0, 2000.0  # carcass underside (the doors clear the switches) and top
N_RECT = 3  # rectangular doors, left of the sloped one
MD = 150.0  # overall depth, face of the mirrors
ROOF_CLEAR = 20.0
DOOR_DROP = 20.0  # doors hang below the carcass: finger grip
MY_BACK = -BACK_T  # back face of the carcass boards
MY_FRONT = -(MD - MIRROR_T - T - FRONT_GAP)  # front edge of the carcass
MB_D = MY_BACK - MY_FRONT  # depth of the carcass boards
XB = WALL_LEN - (MZ1 + ROOF_CLEAR - KNEE_H) / ROOF_TAN  # where the slope starts
TOP_V = T / ROOF_COS  # vertical thickness of the sloped top
HANG_H = 80.0
HANG_TOP = 1900.0  # top of the hanging rails, the light cable comes in above them
SHELF_SETBACK = 10.0


def mtop(x: float) -> float:
    """Top of the mirror cabinet at x."""
    return min(MZ1, roof(x) - ROOF_CLEAR)


m = Model("Badkamermeubel met spiegelkast")


# --- helpers -----------------------------------------------------------------------------
def dowel(face_board: Panel, edge_board: Panel, pt: tuple[float, float, float], spec=DOWEL) -> None:
    fc_dowel(face_board, edge_board, pt, *spec)


def upright_x(name, x_right, y0, z0, height, depth, material=MDF, cut_id="", t=T) -> Panel:
    """Board in a y-z plane. u up, v towards the wall, N = -x: face A looks left, face B right."""
    return m.panel(name, height, depth, t, (x_right, y0, z0), (0, 0, 1), (0, 1, 0), material, cut_id=cut_id)


def flat(name, x0, y0, z0, length, depth, material=MDF, cut_id="", t=T, outline=None) -> Panel:
    """Horizontal board. u right, v towards the wall, N = +z: face A on top."""
    return m.panel(name, length, depth, t, (x0, y0, z0), material=material, cut_id=cut_id, outline=outline)


def upright_y(name, x0, y_back, z0, length, height, material=MDF, cut_id="", t=T, outline=None) -> Panel:
    """Board in an x-z plane. u right, v up, N = -y: face A looks into the room. Origin on the wall-side face."""
    return m.panel(
        name,
        length,
        height,
        t,
        (x0, y_back, z0),
        (1, 0, 0),
        (0, 0, 1),
        material,
        cut_id=cut_id,
        outline=outline,
    )


def along_y(name, x_left, y0, z0, length, height, material=PLY, cut_id="", t=BOX_T) -> Panel:
    """Drawer side: u towards the wall, v up, N = +x: face A looks right, face B left."""
    return m.panel(name, length, height, t, (x_left, y0, z0), (0, 1, 0), (0, 0, 1), material, cut_id=cut_id)


# =========================================================================================
# Vanity carcass
# =========================================================================================
v_left = upright_x("Vanity side left", VX0 + T, VY_FRONT, VC_BOT, VC_H, VC_D, cut_id="V1")
v_right = upright_x("Vanity side right", VX1, VY_FRONT, VC_BOT, VC_H, VC_D, cut_id="V1")
v_bottom = flat("Vanity bottom", VX0 + T, VY_FRONT, VC_BOT, VX1 - VX0 - 2 * T, VC_D, cut_id="V2")

# Partition: stands on the bottom, cut away at the back above the bottom rail for the plumbing.
PART_H = VC_H - T
v_part = m.panel(
    "Vanity partition",
    PART_H,
    VC_D,
    T,
    (V_MID + T / 2, VY_FRONT, VC_BOT + T),
    (0, 0, 1),
    (0, 1, 0),
    MDF,
    outline=[
        (0, 0),
        (PART_H, 0),
        (PART_H, VC_D - NOTCH_D),
        (RAIL_H, VC_D - NOTCH_D),
        (RAIL_H, VC_D),
        (0, VC_D),
    ],
    cut_id="V3",
)
v_part.notes.append("Cut away at the back: the supply and waste of the right bowl cross here.")

Z_RAIL_LOW = VC_BOT + T  # bottom rails stand on the bottom
Z_RAIL_TOP = VC_TOP - RAIL_H
Z_STRETCH = VC_TOP - T
bottom_rails, stretchers = [], []
for i, (x0, x1) in enumerate(COLS):
    side = "left" if i == 0 else "right"
    bottom_rails.append(
        upright_y(f"Vanity bottom rail {side}", x0, 0, Z_RAIL_LOW, x1 - x0, RAIL_H, cut_id="V4")
    )
    stretchers.append(
        flat(f"Vanity front stretcher {side}", x0, VY_FRONT, Z_STRETCH, x1 - x0, STRETCH_W, cut_id="V5")
    )
top_rail_l = upright_y(
    "Vanity top rail left", COLS[0][0], 0, Z_RAIL_TOP, LEFT_RAIL_END - COLS[0][0], RAIL_H, cut_id="V6"
)
top_rail_r = upright_y(
    "Vanity top rail right", COLS[1][0], 0, Z_RAIL_TOP, COLS[1][1] - COLS[1][0], RAIL_H, cut_id="V7"
)
top_rail_l.notes.append("Stops short of the pipes. The free end is carried by the wall anchors.")
top_rail_r.notes.append(
    "The end at the partition is free (partition cut away): angle bracket to the worktop."
)

# Bottom to the sides, partition on the bottom.
for y in spread(VY_FRONT, 0, 4, ROW):
    dowel(v_left, v_bottom, (VX0 + T, y, VC_BOT + T / 2))
    dowel(v_right, v_bottom, (VX1 - T, y, VC_BOT + T / 2))
    dowel(v_bottom, v_part, (V_MID, y, VC_BOT + T))

# Rails and stretchers. Where two boards meet the partition back to back, the dowels are offset.
for i, (x0, x1) in enumerate(COLS):
    outer, outer_x = (v_left, x0) if i == 0 else (v_right, x1)
    part_x = x1 if i == 0 else x0
    shift = 0.0 if i == 0 else 20.0
    rail, stretcher = bottom_rails[i], stretchers[i]
    for z in (Z_RAIL_LOW + 25, Z_RAIL_LOW + 80):
        dowel(outer, rail, (outer_x, -T / 2, z))
        dowel(v_part, rail, (part_x, -T / 2, z + shift))
    for x in spread(x0, x1, 4, 80):
        dowel(v_bottom, rail, (x, -T / 2, Z_RAIL_LOW))
    for y in (VY_FRONT + 16, VY_FRONT + 48):
        dowel(outer, stretcher, (outer_x, y, Z_STRETCH + T / 2))
        dowel(v_part, stretcher, (part_x, y + (shift and 16.0), Z_STRETCH + T / 2))
    # Worktop screws through the stretcher, oversize so the solid oak can move.
    for x in spread(x0, x1, 3, 100):
        stretcher.drill(x - x0, STRETCH_W / 2, 8, through=True, purpose="worktop screw, oversize")
    # Wall anchors.
    for x in spread(x0, x1, 3, 90):
        rail.drill(x - x0, RAIL_H / 2, 8, through=True, purpose="wall anchor")
for z in (Z_RAIL_TOP + 30, Z_RAIL_TOP + 90):
    dowel(v_left, top_rail_l, (COLS[0][0], -T / 2, z))
    dowel(v_right, top_rail_r, (COLS[1][1], -T / 2, z))
for rail in (top_rail_l, top_rail_r):
    for u in spread(0, rail.size[0], 3, 70):
        rail.drill(u, RAIL_H / 2, 8, through=True, purpose="wall anchor")

# Worktop with the bowl wastes and the tap holes.
worktop = flat("Worktop", VX0, -VD, VC_TOP, VX1 - VX0, VD, OAK, cut_id="W1", t=TOP_T)
BOWL_X = [(x0 + x1) / 2 for x0, x1 in COLS]
for cx in BOWL_X:
    worktop.drill(cx - VX0, BOWL_Y + VD, WASTE_D, through=True, purpose="bowl waste")
    worktop.drill(cx - VX0, TAP_Y + VD, TAP_D, through=True, purpose="tap")
worktop.notes.append("Check the waste and tap holes against the chosen bowls and taps before cutting.")
worktop.notes.append("Solid oak: seal all faces, including the holes. Screwed from below, not glued.")


# =========================================================================================
# Drawers
# =========================================================================================
def drawer(
    tag: str, col: tuple[float, float], z_front: float, box_h: float, z_box: float, trap_x: float | None
):
    """One drawer: front, box and bottom. `trap_x` adds the U-shaped cutout around the trap."""
    ci = COLS.index(col)
    fx0 = VX0 + ci * (FRONT_W + GAP)
    kind = "upper" if trap_x is not None else "lower"
    front = upright_y(
        f"Drawer front {tag}", fx0, VY_FRONT - FRONT_GAP, z_front, FRONT_W, FRONT_H, cut_id="F1"
    )
    for du in (-HANDLE_SPACING / 2, HANDLE_SPACING / 2):
        front.drill(FRONT_W / 2 + du, FRONT_H - HANDLE_DROP, 5, through=True, purpose="handle")

    bx0, bx1 = col[0] + RUNNER_CLEAR, col[1] - RUNNER_CLEAR  # box outside
    ix0, ix1 = bx0 + BOX_T, bx1 - BOX_T  # box inside
    cid = "DU" if kind == "upper" else "DL"
    s_l = along_y(f"Drawer {tag} side left", bx0, BOX_Y0, z_box, RUNNER, box_h, cut_id=f"{cid}1")
    s_r = along_y(f"Drawer {tag} side right", ix1, BOX_Y0, z_box, RUNNER, box_h, cut_id=f"{cid}1")
    b_front = upright_y(
        f"Drawer {tag} box front",
        ix0,
        BOX_Y0 + BOX_T,
        z_box,
        ix1 - ix0,
        box_h,
        PLY,
        cut_id=f"{cid}2",
        t=BOX_T,
    )
    # Bottom in a groove in the sides and the box front; it slides in from the back, under the back.
    g0, g1 = GROOVE_UP, GROOVE_UP + BOX_BOTTOM_T + GROOVE_SLACK
    s_l.pocket(0, g0, RUNNER, g1, GROOVE_DEPTH, face="A", purpose="bottom groove")
    s_r.pocket(0, g0, RUNNER, g1, GROOVE_DEPTH, face="B", purpose="bottom groove")
    b_front.pocket(0, g0, ix1 - ix0, g1, GROOVE_DEPTH, face="B", purpose="bottom groove")
    tongue = GROOVE_DEPTH - GROOVE_SLACK
    by0 = BOX_Y0 + BOX_T - tongue
    b_len, b_dep = ix1 - ix0 + 2 * tongue, BOX_Y1 - by0
    outline = None
    if trap_x is not None:
        n0, n1, nf = (
            trap_x - TRAP_W / 2 - (ix0 - tongue),
            trap_x + TRAP_W / 2 - (ix0 - tongue),
            TRAP_FRONT - by0,
        )
        outline = [
            (0, 0),
            (b_len, 0),
            (b_len, b_dep),
            (n1, b_dep),
            (n1, nf),
            (n0, nf),
            (n0, b_dep),
            (0, b_dep),
        ]
    flat(
        f"Drawer {tag} bottom",
        ix0 - tongue,
        by0,
        z_box + GROOVE_UP,
        b_len,
        b_dep,
        PLY8,
        f"{cid}3",
        BOX_BOTTOM_T,
        outline,
    )

    z_up = z_box + GROOVE_UP + BOX_BOTTOM_T  # the back and the cheeks sit on the bottom
    up_h = box_h - GROOVE_UP - BOX_BOTTOM_T
    zs_front = (z_box + 40, z_box + box_h - 30)
    zs_back = (z_up + 30, z_box + box_h - 30)
    for z in zs_front:
        dowel(s_l, b_front, (ix0, BOX_Y0 + BOX_T / 2, z), DOWEL_BOX)
        dowel(s_r, b_front, (ix1, BOX_Y0 + BOX_T / 2, z), DOWEL_BOX)
    # Screws from inside the box into the drawer front.
    for u in spread(0, ix1 - ix0, 4, 60):
        for v in (45, box_h - 35):
            b_front.drill(u, v, 4.5, through=True, purpose="screw into the drawer front")

    y_back = BOX_Y1 - BOX_T / 2
    if trap_x is None:
        back = upright_y(f"Drawer {tag} back", ix0, BOX_Y1, z_up, ix1 - ix0, up_h, PLY, f"{cid}4", BOX_T)
        for z in zs_back:
            dowel(s_l, back, (ix0, y_back, z), DOWEL_BOX)
            dowel(s_r, back, (ix1, y_back, z), DOWEL_BOX)
        return
    # Cutout around the trap: a cross cheek in front of it, a cheek on either side, the back in two pieces.
    cx0, cx1 = trap_x - TRAP_W / 2, trap_x + TRAP_W / 2
    cross = upright_y(
        f"Drawer {tag} trap cheek front",
        cx0 - BOX_T,
        TRAP_FRONT,
        z_up,
        TRAP_W + 2 * BOX_T,
        up_h,
        PLY,
        f"{cid}5",
        BOX_T,
    )
    ch_l = along_y(
        f"Drawer {tag} trap cheek left",
        cx0 - BOX_T,
        TRAP_FRONT,
        z_up,
        BOX_Y1 - TRAP_FRONT,
        up_h,
        cut_id=f"{cid}6",
    )
    ch_r = along_y(
        f"Drawer {tag} trap cheek right", cx1, TRAP_FRONT, z_up, BOX_Y1 - TRAP_FRONT, up_h, cut_id=f"{cid}6"
    )
    back_l = upright_y(
        f"Drawer {tag} back left", ix0, BOX_Y1, z_up, cx0 - BOX_T - ix0, up_h, PLY, f"{cid}4", BOX_T
    )
    back_r = upright_y(
        f"Drawer {tag} back right", cx1 + BOX_T, BOX_Y1, z_up, ix1 - cx1 - BOX_T, up_h, PLY, f"{cid}4", BOX_T
    )
    for z in zs_back:
        dowel(s_l, back_l, (ix0, y_back, z), DOWEL_BOX)
        dowel(s_r, back_r, (ix1, y_back, z), DOWEL_BOX)
        dowel(ch_l, back_l, (cx0 - BOX_T, y_back, z), DOWEL_BOX)
        dowel(ch_r, back_r, (cx1 + BOX_T, y_back, z), DOWEL_BOX)
        dowel(cross, ch_l, (cx0 - BOX_T / 2, TRAP_FRONT, z), DOWEL_BOX)
        dowel(cross, ch_r, (cx1 + BOX_T / 2, TRAP_FRONT, z), DOWEL_BOX)


Z_FRONT_LOW = VC_BOT
Z_FRONT_UP = VC_BOT + FRONT_H + GAP
for i, col in enumerate(COLS):
    side = "left" if i == 0 else "right"
    drawer(f"lower {side}", col, Z_FRONT_LOW, BOX_H_LOW, VC_BOT + T + 12, None)
    drawer(f"upper {side}", col, Z_FRONT_UP, BOX_H_UP, Z_FRONT_UP + 15, BOWL_X[i])

# =========================================================================================
# Mirror cabinet
# =========================================================================================
M_IN_Z0, M_IN_Z1 = MZ0 + T, MZ1 - T  # inside of bottom and flat top
DOOR_W = (XB - MX0 - N_RECT * GAP) / N_RECT  # the rectangular doors
X_MIDS = [
    MX0 + (k + 1) * (DOOR_W + GAP) - GAP / 2 for k in range(N_RECT - 1)
]  # partitions behind the door gaps
PS_L, PS_R = XB - GAP / 2 - T / 2, XB - GAP / 2 + T / 2  # partition at the slope, both doors lap it equally
_faces = [MX0 + T] + [x + d for x in X_MIDS for d in (-T / 2, T / 2)] + [PS_L, PS_R, MX1 - T]
BAYS = tuple(zip(_faces[0::2], _faces[1::2], strict=True))  # inner x range per bay

c_left = upright_x("Mirror cabinet side left", MX0 + T, MY_FRONT, MZ0, MZ1 - MZ0, MB_D, cut_id="M1")
c_bottom = flat("Mirror cabinet bottom", MX0 + T, MY_FRONT, MZ0, MX1 - MX0 - 2 * T, MB_D, cut_id="M2")
c_top = flat("Mirror cabinet top", MX0 + T, MY_FRONT, M_IN_Z1, PS_L - MX0 - T, MB_D, cut_id="M3")
c_mids = [
    upright_x(
        f"Mirror cabinet partition {k + 1}",
        x + T / 2,
        MY_FRONT,
        M_IN_Z0,
        M_IN_Z1 - M_IN_Z0,
        MB_D,
        cut_id="M4",
    )
    for k, x in enumerate(X_MIDS)
]

# Partition at the start of the slope: full height, its top right corner chamfered to the roof line.
c_ps = m.add(
    Panel(
        "Mirror cabinet partition at slope",
        [(0, 0), (MZ1 - M_IN_Z0, 0), (MZ1 - M_IN_Z0, MB_D), (0, MB_D)],
        T,
        (PS_R, MY_FRONT, M_IN_Z0),
        (0, 0, 1),
        (0, 1, 0),
        MDF,
        "M5",
        world_profile=[(PS_L, M_IN_Z0), (PS_R, M_IN_Z0), (PS_R, mtop(PS_R)), (XB, MZ1), (PS_L, MZ1)],
        y_range=(MY_FRONT, MY_BACK),
    )
)
c_ps.notes.append(
    f"Top edge: chamfer the corner on face B at {ROOF_DEG:.1f} degrees, {PS_R - XB:.1f} wide, to follow the roof line."
)

# Right side: top edge bevelled to the slope, under the sloped top.
SIDE_R_H = mtop(MX1 - T) - TOP_V - MZ0  # long point, on the inside face
c_right = m.add(
    Panel(
        "Mirror cabinet side right",
        [(0, 0), (SIDE_R_H, 0), (SIDE_R_H, MB_D), (0, MB_D)],
        T,
        (MX1, MY_FRONT, MZ0),
        (0, 0, 1),
        (0, 1, 0),
        MDF,
        "M6",
        world_profile=[
            (MX1 - T, MZ0),
            (MX1, MZ0),
            (MX1, mtop(MX1) - TOP_V),
            (MX1 - T, mtop(MX1 - T) - TOP_V),
        ],
        y_range=(MY_FRONT, MY_BACK),
    )
)
c_right.notes.append(
    f"Top edge bevelled {ROOF_DEG:.1f} degrees across the thickness; the height is the long point (face A)."
)

# Sloped top: from the partition down over the right side. Both ends are cut plumb.
# u runs down the slope, v towards the wall, N = up and out (face A is the outside).
SLOPE_BEVEL = T * ROOF_TAN  # how far a plumb cut runs along the board
SLOPE_LEN = (MX1 - PS_R) / ROOF_COS + SLOPE_BEVEL
SLOPE_U = (ROOF_COS, 0.0, -ROOF_SIN)
_slope_start = (PS_R, MY_FRONT, mtop(PS_R) - TOP_V)
c_slope = m.add(
    Panel(
        "Mirror cabinet sloped top",
        [(0, 0), (SLOPE_LEN, 0), (SLOPE_LEN, MB_D), (0, MB_D)],
        T,
        tuple(p - SLOPE_BEVEL * u for p, u in zip(_slope_start, SLOPE_U, strict=True)),
        SLOPE_U,
        (0, 1, 0),
        MDF,
        "M7",
        world_profile=[
            (PS_R, mtop(PS_R) - TOP_V),
            (MX1, mtop(MX1) - TOP_V),
            (MX1, mtop(MX1)),
            (PS_R, mtop(PS_R)),
        ],
        y_range=(MY_FRONT, MY_BACK),
    )
)
c_slope.notes.append(
    f"Both ends cut plumb: {ROOF_DEG:.1f} degrees across the thickness, the length is the long point to long point."
)
c_slope.notes.append("Glued and screwed to the partition (through the partition) and onto the right side.")

# Bay i sits between uprights[i] (its face B) and uprights[i + 1] (face A).
uprights = [c_left, *c_mids, c_ps, c_right]

# Carcass dowels.
M_YS = (MY_FRONT + 30, MY_BACK - 30)
for y in M_YS:
    dowel(c_left, c_bottom, (MX0 + T, y, MZ0 + T / 2))
    dowel(c_right, c_bottom, (MX1 - T, y, MZ0 + T / 2))
    dowel(c_left, c_top, (MX0 + T, y, M_IN_Z1 + T / 2))
    dowel(c_ps, c_top, (PS_L, y, M_IN_Z1 + T / 2))
    for c_mid, x_mid in zip(c_mids, X_MIDS, strict=True):
        dowel(c_bottom, c_mid, (x_mid, y, M_IN_Z0))
        dowel(c_top, c_mid, (x_mid, y, M_IN_Z1))
    dowel(c_bottom, c_ps, ((PS_L + PS_R) / 2, y, M_IN_Z0))

# Hanging rails in the rectangular bays, in front of the back.
hang = []
for i, (x0, x1) in enumerate(BAYS[:-1]):
    rail = upright_y(
        f"Mirror cabinet hanging rail {i + 1}",
        x0,
        MY_BACK,
        HANG_TOP - HANG_H,
        x1 - x0,
        HANG_H,
        cut_id=f"H{i + 1}",
    )
    hang.append(rail)
    left_board, right_board = uprights[i], uprights[i + 1]
    stagger = 16 * (i % 2)  # rails meet a partition back to back
    for z in (HANG_TOP - HANG_H + 16 + stagger, HANG_TOP - HANG_H + 48 + stagger):
        dowel(left_board, rail, (x0, MY_BACK - T / 2, z))
        dowel(right_board, rail, (x1, MY_BACK - T / 2, z))
    for u in spread(0, x1 - x0, 2, 90):
        rail.drill(u, HANG_H / 2, 8, through=True, purpose="wall anchor")

# Back: one piece following the roof line, screwed onto the rear edges.
back = upright_y(
    "Mirror cabinet back",
    MX0,
    0,
    MZ0,
    MX1 - MX0,
    MZ1 - MZ0,
    BACK,
    "M9",
    BACK_T,
    outline=[(0, 0), (MX1 - MX0, 0), (MX1 - MX0, mtop(MX1) - MZ0), (XB - MX0, MZ1 - MZ0), (0, MZ1 - MZ0)],
)
back.drill(LIGHT_X - MX0, LIGHT_Z - MZ0, 30, through=True, purpose="light cable")
for x0, x1 in BAYS[:-1]:
    for u in spread(0, x1 - x0, 2, 90):
        back.drill(x0 + u - MX0, HANG_TOP - HANG_H / 2 - MZ0, 8, through=True, purpose="wall anchor")
for x in spread(BAYS[-1][0], BAYS[-1][1], 2, 80):
    back.drill(x - MX0, M_IN_Z0 + 120 - MZ0, 6, through=True, purpose="wall screw")
back.notes.append("Screwed onto the rear edges of the carcass every 150.")

# Shelves on pins: two in each rectangular bay, one under the slope.
SHELF_D = MB_D - SHELF_SETBACK
PIN_ROWS = (ROW, MB_D - ROW)
shelf_levels = [(M_IN_Z0 + 242, M_IN_Z0 + 502)] * N_RECT + [(M_IN_Z0 + 202,)]
for i, (x0, x1) in enumerate(BAYS):
    lb, lf, rb, rf = uprights[i], "B", uprights[i + 1], "A"
    for n, z_shelf in enumerate(shelf_levels[i]):
        flat(
            f"Mirror cabinet shelf {i + 1}.{n + 1}",
            x0 + 1,
            MY_FRONT + SHELF_SETBACK,
            z_shelf,
            x1 - x0 - 2,
            SHELF_D,
            cut_id=f"L{i + 1}",
        )
        for k in (-2, -1, 0, 1, 2):
            z = z_shelf + k * PITCH
            for v in PIN_ROWS:
                lb.drill(z - lb.origin[2], v, PIN_D, PIN_DEPTH, face=lf, purpose="shelf pin")
                rb.drill(z - rb.origin[2], v, PIN_D, PIN_DEPTH, face=rf, purpose="shelf pin")

# Doors: 18 MDF with a 4 mm mirror glued on. u right, v up, face A looks into the room.
DOOR_Z0 = MZ0 - DOOR_DROP
DOOR_Y = MY_FRONT - FRONT_GAP
DOOR_H = MZ1 - DOOR_Z0
D_SLOPE_X0 = XB
HINGE_ZS = (DOOR_Z0 + 100, MZ1 - 80)
HINGE_ZS_STAGGERED = (HINGE_ZS[0] + 48, HINGE_ZS[1] - 64)  # second door on the same partition
_rect = [(0, 0), (DOOR_W, 0), (DOOR_W, DOOR_H), (0, DOOR_H)]
# name, x0, outline, hinge board, plate face, hinge side, hinge heights.
# Door 1 hinges on the left side, the middle doors on the partition to their left,
# the last rectangular door and the sloped door share the partition at the slope.
door_defs = [
    (
        f"Mirror door {k + 1}",
        MX0 + k * (DOOR_W + GAP),
        _rect,
        c_ps if k == N_RECT - 1 else uprights[k],
        "A" if k == N_RECT - 1 else "B",
        "R" if k == N_RECT - 1 else "L",
        HINGE_ZS,
    )
    for k in range(N_RECT)
]
door_defs.append(
    (
        f"Mirror door {N_RECT + 1} (sloped)",
        D_SLOPE_X0,
        [(0, 0), (MX1 - D_SLOPE_X0, 0), (MX1 - D_SLOPE_X0, mtop(MX1) - DOOR_Z0), (0, DOOR_H)],
        c_ps,
        "B",
        "L",
        HINGE_ZS_STAGGERED,
    )
)
n_hinges = 0
for idx, (name, x0, outline, board, plate_face, hinge_side, hinge_zs) in enumerate(door_defs):
    width = outline[1][0]
    door = upright_y(name, x0, DOOR_Y, DOOR_Z0, width, DOOR_H, cut_id=f"D{idx + 1}", outline=outline)
    upright_y(
        f"Mirror {idx + 1}", x0, DOOR_Y - T, DOOR_Z0, width, DOOR_H, MIRROR, f"G{idx + 1}", MIRROR_T, outline
    )
    cup_u = CUP_EDGE if hinge_side == "L" else width - CUP_EDGE
    for z in hinge_zs:
        door.drill(cup_u, z - DOOR_Z0, CUP_D, CUP_DEPTH, face="B", purpose="hinge cup")
        for dz in (-PITCH / 2, PITCH / 2):
            board.drill(
                z + dz - board.origin[2], ROW, PLATE_D, PLATE_DEPTH, face=plate_face, purpose="hinge plate"
            )
        n_hinges += 1
    door.notes.append("Mirror glued on face A with mirror adhesive, same outline as the door.")

# =========================================================================================
# Checks. Model.export also checks that holes do not meet and that no two boards overlap.
# =========================================================================================
# The mirror cabinet must stay under the roof, the vanity clear of the bath.
for p in m.panels:
    (x_min, _, _), (x_max, _, z_max) = p.bbox()
    if x_max > VX1 + 0.01 or x_min < VX0 - 0.01:
        raise ValueError(f"{p.name}: x {x_min:.3f}..{x_max:.3f} is outside {VX0}..{VX1}")
    if z_max > roof(x_min) - ROOF_CLEAR + 1e-6 and z_max > MZ1 + 1e-6:
        raise ValueError(f"{p.name}: too close to the roof")

# The pipes come out of the wall clear of every board, the switches stay free.
PIPE_STUB = 95.0  # how far a pipe and its fitting reach out of the wall
for label, px, pz in (
    ("the supply", SUPPLY_X, SUPPLY_Z),
    ("the second supply (position assumed)", SUPPLY_X + 150, SUPPLY_Z),
    ("the waste", WASTE_X, WASTE_Z),
):
    m.keep_clear_cylinder(label, (px, 0, pz), (0, -1, 0), 40.0, PIPE_STUB)
m.keep_clear_box(
    "the switches",
    (SWITCH_BOX[0] - 30, -VD, SWITCH_BOX[2] - 30),
    (SWITCH_BOX[1] + 30, 0, SWITCH_BOX[3] + 30),
)

n8 = sum(1 for p in m.panels for o in p.ops if o.kind == "edge_hole" and o.d == 8)
n6 = sum(1 for p in m.panels for o in p.ops if o.kind == "edge_hole" and o.d == 6)
n_pins = sum(len(levels) for levels in shelf_levels) * 4
m.hardware = [
    {"name": "Dowels", "spec": "Ø8 × 35, glued", "where": "carcass joints", "qty": n8},
    {"name": "Dowels", "spec": "Ø6 × 30, glued", "where": "drawer boxes", "qty": n6},
    {
        "name": "Drawer runners",
        "spec": "350 full extension, soft close, side mounted, 45 kg, pairs",
        "where": "4 drawers",
        "qty": 4,
    },
    {
        "name": "Handles",
        "spec": f"bar handle, {HANDLE_SPACING:.0f} hole spacing",
        "where": "drawer fronts",
        "qty": 4,
    },
    {
        "name": "Hinges",
        "spec": "Ø35 cup, soft close, full overlay",
        "where": "mirror door 1",
        "qty": len(HINGE_ZS),
    },
    {
        "name": "Hinges",
        "spec": "Ø35 cup, soft close, half overlay",
        "where": "the other mirror doors",
        "qty": n_hinges - len(HINGE_ZS),
    },
    {"name": "Shelf pins", "spec": "Ø5", "where": "mirror cabinet shelves", "qty": n_pins},
    {
        "name": "Wall anchors",
        "spec": "Ø8 frame anchors for brick, 100 long",
        "where": f"vanity rails (12), mirror cabinet rails ({2 * N_RECT})",
        "qty": 12 + 2 * N_RECT,
    },
    {"name": "Wall screws", "spec": "5 × 60 with plug", "where": "mirror cabinet back, sloped bay", "qty": 2},
    {
        "name": "Angle brackets",
        "spec": "slotted, screws 4 × 20 into the worktop",
        "where": "worktop to the top rails and the partition",
        "qty": 6,
    },
    {
        "name": "Worktop screws",
        "spec": "4 × 35 with washer",
        "where": "through the front stretchers",
        "qty": 6,
    },
    {
        "name": "Mirror adhesive",
        "spec": "neutral, for mirrors",
        "where": f"{len(door_defs)} mirrors on the doors",
        "qty": 1,
    },
    {
        "name": "Space-saving traps",
        "spec": "Ø32, flat",
        "where": "both bowls, the wall waste is at 650",
        "qty": 2,
    },
]

# --- what the building plan (plan.py) labels ---------------------------------------------------
m.meta["dims"] = {
    "vanity_x": [VX0, VX1],
    "vanity_depth": VD,
    "worktop_top": V_TOP,
    "worktop_t": TOP_T,
    "carcass_z": [VC_BOT, VC_TOP],
    "carcass_depth": VC_D,
    "runner": RUNNER,
    "bowl_y": BOWL_Y,
    "mirror_x": [MX0, MX1],
    "mirror_z": [MZ0, MZ1],
    "mirror_depth": MD,
    "mirror_carcass_depth": MB_D + BACK_T,
    "door_z0": DOOR_Z0,
    "slope_x": XB,
    "mirror_top_end": mtop(MX1),
    "roof_clear": ROOF_CLEAR,
    "gap": GAP,
    "hinge_sides": [d[5] for d in door_defs],
    "hang_z": [HANG_TOP - HANG_H, HANG_TOP],
}
m.meta["site"] = {
    "wall_len": WALL_LEN,
    "knee_h": KNEE_H,
    "roof_deg": ROOF_DEG,
    "ceiling": CEILING,
    "bath_w": BATH_W,
    "light": [LIGHT_X, LIGHT_Z],
    "switch": SWITCH_BOX,
    "pipes": {"supply": [SUPPLY_X, SUPPLY_Z], "waste": [WASTE_X, WASTE_Z]},
    "bowls": [[cx, BOWL_Y] for cx in BOWL_X],
    "bowl_d": BOWL_D,
    "tap_y": TAP_Y,
    "worktop_z": V_TOP,
}

# --- the room render (woodwork fc-render) ---------------------------------------------------------
ROOM_DEPTH = 2740.0  # width of the knee wall, how far the room runs from the vanity wall
OPENING_W, OPENING_H = 850.0, 2100.0  # door opening, estimated: only for context in the render
X_FLAT = WALL_LEN - (CEILING - KNEE_H) / ROOF_TAN  # where the roof meets the flat ceiling
SLAB = 2.0  # roof, ceiling and knee wall are thin skins: a thick slab shows as a black band in the front view
X_ROOM0 = -OPENING_W - 150
props = [
    {
        "kind": "box",
        "name": "Floor",
        "min": (X_ROOM0, -ROOM_DEPTH, -50),
        "max": (WALL_LEN, 0, 0),
        "look": "floor",
    },
    {
        "kind": "prism",
        "name": "Wall",
        "profile": [
            (0, 0),
            (WALL_LEN, 0),
            (WALL_LEN, KNEE_H),
            (X_FLAT, CEILING),
            (X_ROOM0, CEILING),
            (X_ROOM0, 0),
            (-OPENING_W, 0),
            (-OPENING_W, OPENING_H),
            (0, OPENING_H),
        ],
        "y": (0, 100),
    },
    {
        "kind": "box",
        "name": "Knee wall",
        "min": (WALL_LEN, -ROOM_DEPTH, 0),
        "max": (WALL_LEN + SLAB, 0, KNEE_H),
    },
    {
        "kind": "prism",
        "name": "Roof",
        "profile": [
            (WALL_LEN, KNEE_H),
            (WALL_LEN + SLAB, KNEE_H),
            (X_FLAT + SLAB / ROOF_TAN, CEILING + SLAB),
            (X_FLAT, CEILING),
        ],
        "y": (-ROOM_DEPTH, 0),
    },
    {
        "kind": "box",
        "name": "Ceiling",
        "min": (X_ROOM0, -ROOM_DEPTH, CEILING),
        "max": (X_FLAT + SLAB / ROOF_TAN, 0, CEILING + SLAB),
    },
    {
        "kind": "box",
        "name": "Bath",
        "min": (WALL_LEN - BATH_W, -1800, 0),
        "max": (WALL_LEN, 0, 560),
        "look": "ceramic",
    },
    {
        "kind": "box",
        "name": "Bath inside",
        "min": (WALL_LEN - BATH_W + 60, -1740, 558),
        "max": (WALL_LEN - 60, -60, 561),
        "look": "basin",
    },
    {
        "kind": "box",
        "name": "Switches",
        "min": (SWITCH_BOX[0], -10, SWITCH_BOX[2]),
        "max": (SWITCH_BOX[1], 0, SWITCH_BOX[3]),
        "look": "plate",
    },
]
for i, cx in enumerate(BOWL_X):
    r = BOWL_D / 2
    props += [
        {
            "kind": "cone",
            "name": f"Bowl {i}",
            "at": (cx, BOWL_Y),
            "z": (V_TOP, V_TOP + 130),
            "r": (r * 0.72, r),
            "look": "ceramic",
        },
        {
            "kind": "cone",
            "name": f"Bowl inside {i}",
            "at": (cx, BOWL_Y),
            "z": (V_TOP + 128, V_TOP + 131),
            "r": (r - 12, r - 12),
            "look": "basin",
        },
        {
            "kind": "cone",
            "name": f"Tap {i}",
            "at": (cx, TAP_Y),
            "z": (V_TOP, V_TOP + 290),
            "r": (20, 20),
            "look": "black",
        },
        {
            "kind": "box",
            "name": f"Spout {i}",
            "min": (cx - 11, TAP_Y - 150, V_TOP + 268),
            "max": (cx + 11, TAP_Y, V_TOP + 290),
            "look": "black",
        },
    ]
# Bar handles, parented to their drawer front so they move with it.
fronts = [p for p in m.panels if p.name.startswith("Drawer front")]
for p in fronts:
    (x0, y_face, _), (x1, _, z1) = p.bbox()
    cx, z = (x0 + x1) / 2, z1 - HANDLE_DROP
    props.append(
        {
            "kind": "cone",
            "axis": "X",
            "name": f"Handle {p.name}",
            "at": (y_face - 28, z),
            "z": (cx - 120, cx + 120),
            "r": (6, 6),
            "look": "black",
            "parent": p.name,
        }
    )
    for dx in (-HANDLE_SPACING / 2, HANDLE_SPACING / 2):
        props.append(
            {
                "kind": "box",
                "name": f"Handle post {p.name}",
                "min": (cx + dx - 5, y_face - 28, z - 5),
                "max": (cx + dx + 5, y_face, z + 5),
                "look": "black",
                "parent": p.name,
            }
        )
MID_X = (VX0 + VX1) / 2
m.meta["scene"] = {
    "props": props,
    "lights": [
        {"at": (200, -2400, 2400), "target": (1000, 0, 1100), "power": 60, "size": 2000},
        {"at": (2000, -2200, 1200), "target": (1000, 0, 1100), "power": 15, "size": 1500},
    ],
    "open": [
        {
            "names": [p.name for p in m.panels if p.name.startswith(("Drawer upper", "Drawer front upper"))],
            "move": (0, -300, 0),
        },
        {
            "names": [p.name for p in m.panels if p.name.startswith(("Drawer lower", "Drawer front lower"))],
            "move": (0, -170, 0),
        },
        *(
            {
                "names": [d[0], f"Mirror {k + 1}"],
                "pivot": (d[1] + (d[2][1][0] if d[5] == "R" else 0.0), DOOR_Y),
                "angle": 100 if d[5] == "R" else -100,
            }
            for k, d in enumerate(door_defs)
        ),
    ],
    "shots": [
        {"name": "closed", "at": (150, -2600, 1550), "target": (MID_X + 150, 0, 1150)},
        {"name": "front", "at": (MID_X + 200, -2700, 1250), "target": (MID_X + 200, 0, 1250), "ortho": 3300},
        {"name": "open", "at": (150, -2600, 1750), "target": (MID_X + 150, 0, 1100), "open": True},
    ],
}

manifest = m.export(os.environ["WOODWORK_OUT"])
print(f"exported {len(manifest['panels'])} panels, {n8} + {n6} dowels, to {os.environ['WOODWORK_OUT']}")
print(f"slope starts at x {XB:.1f}; cabinet top at the bath end {mtop(MX1):.1f}; door width {DOOR_W:.1f}")
