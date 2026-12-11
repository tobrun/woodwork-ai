"""Bedside table, 450 W x 400 D x 550 H, from 18 mm birch plywood.

Request this was written from: "A bedside table, 45 wide, 40 deep, 55 high, open
front with one fixed shelf halfway, 8 mm back in a rebate, dowelled together, a
cable hole in the back, ready for the CNC."

Run:  uv run woodwork fc examples/bedside-table/model.py -o examples/bedside-table/out
Frame: x right, y back (away from the viewer), z up. mm.
"""

import os
import sys

sys.path.insert(0, os.environ["WOODWORK_SRC"])

from woodwork.fc import Model, dowel, spread  # noqa: E402

W, D, H, T, TB, REB = 450.0, 400.0, 550.0, 18.0, 8.0, 8.0
PLY = "18 birch plywood"
SHELF_Z = 260.0  # underside of the fixed shelf
DOWEL_D, FACE_DEPTH, EDGE_DEPTH = 8.0, 12.0, 25.0

m = Model("Bedside table")

# Sides stand on the floor, top and bottom sit between them.
# Side frame: u up (z), v back (y), N = U x V = -x  ->  face A faces left (-x), face B faces right (+x).
left = m.panel("Side left", H, D, T, origin=(T, 0, 0), U=(0, 0, 1), V=(0, 1, 0), material=PLY, cut_id="S1")
right = m.panel("Side right", H, D, T, origin=(W, 0, 0), U=(0, 0, 1), V=(0, 1, 0), material=PLY, cut_id="S2")
# Horizontal boards: u right (x), v back (y), N = +z  ->  face A on top.
inner = W - 2 * T
top = m.panel("Top", inner, D, T, origin=(T, 0, H - T), material=PLY, cut_id="H1")
bottom = m.panel("Bottom", inner, D, T, origin=(T, 0, 60), material=PLY, cut_id="H2")
shelf = m.panel(
    "Shelf", inner, D - 20 - TB, T, origin=(T, 20, SHELF_Z), material=PLY, cut_id="H3"
)  # stops at the back
# Back sits REB deep in the rebates of the sides, the top and the bottom.
# u right, v up, N = -y: face A is the inside face.
BACK_Z0 = 60 + T - REB  # bottom of the rebate in the bottom board
BACK_Z1 = H - T + REB  # bottom of the rebate in the top board
back = m.panel(
    "Back",
    W - 2 * T + 2 * REB,
    BACK_Z1 - BACK_Z0,
    TB,
    origin=(T - REB, D, BACK_Z0),
    U=(1, 0, 0),
    V=(0, 0, 1),
    material="8 birch plywood",
    cut_id="B1",
)

# Dowel joints: each dowel is one world point on the joint plane. `dowel` drills the face hole in the
# side and the edge hole in the horizontal board from it, so the two halves cannot drift apart.
for board, z_mid in ((top, H - T / 2), (bottom, 60 + T / 2), (shelf, SHELF_Z + T / 2)):
    for y in spread(board.origin[1], D - REB, 3, 37.0):  # clear of the back rebate
        dowel(left, board, (T, y, z_mid), DOWEL_D, FACE_DEPTH, EDGE_DEPTH)
        dowel(right, board, (W - T, y, z_mid), DOWEL_D, FACE_DEPTH, EDGE_DEPTH)

# Back rebates along the back edge: sides (inner face) and top (underside) and bottom (top face).
left.pocket(60, D - TB - 0.5, H, D, REB, face="B", purpose="back rebate")
right.pocket(60, D - TB - 0.5, H, D, REB, face="A", purpose="back rebate")
top.pocket(0, D - TB - 0.5, inner, D, REB, face="B", purpose="back rebate")
bottom.pocket(0, D - TB - 0.5, inner, D, REB, face="A", purpose="back rebate")

# Cable hole: Ø60 through the back, 80 above the shelf, centred.
back.drill(back.size[0] / 2, SHELF_Z + T + 80 - BACK_Z0, 60, through=True, purpose="cable hole")

m.hardware = [
    {"name": "Dowels", "spec": "Ø8 × 35", "where": "all joints", "qty": 18},
    {"name": "Felt pads", "spec": "Ø20", "where": "under the sides", "qty": 4},
]
# Texts for the building plan (woodwork fc-plan).
m.meta["plan"] = {
    "intro": "Open bedside table with one fixed shelf, dowelled, with an 8 mm back in a rebate.",
    "notes": [
        "Glue and dowel the top, bottom and shelf between the sides. Check for square on the diagonals.",
        "Slide the back into the rebates and pin it; it squares the carcass.",
    ],
}
manifest = m.export(os.environ["WOODWORK_OUT"])
print(f"exported {len(manifest['panels'])} panels to {os.environ['WOODWORK_OUT']}")
