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

from woodwork.fc import Model  # noqa: E402

W, D, H, T, TB, REB = 450.0, 400.0, 550.0, 18.0, 8.0, 8.0
PLY = "18 birch plywood"
SHELF_Z = 260.0  # underside of the fixed shelf
DOWEL_D, FACE_DEPTH, EDGE_DEPTH = 8.0, 12.0, 25.0
dowel_v = [37.0, D / 2, D - 37.0 - REB]  # positions along the depth, clear of the back rebate

m = Model("Bedside table")

# Sides stand on the floor, top and bottom sit between them.
# Side frame: u up (z), v back (y), N = U x V = -x  ->  face A faces left (-x), face B faces right (+x).
left = m.panel("Side left", H, D, T, origin=(T, 0, 0), U=(0, 0, 1), V=(0, 1, 0), material=PLY, cut_id="S1")
right = m.panel("Side right", H, D, T, origin=(W, 0, 0), U=(0, 0, 1), V=(0, 1, 0), material=PLY, cut_id="S2")
# Horizontal boards: u right (x), v back (y), N = +z  ->  face A on top.
inner = W - 2 * T
top = m.panel("Top", inner, D, T, origin=(T, 0, H - T), material=PLY, cut_id="H1")
bottom = m.panel("Bottom", inner, D, T, origin=(T, 0, 60), material=PLY, cut_id="H2")
shelf = m.panel("Shelf", inner, D - 20, T, origin=(T, 20, SHELF_Z), material=PLY, cut_id="H3")
# Back sits in the rebate: u right, v up, N = -y (face A faces the viewer... from behind: it is the inside face).
back = m.panel(
    "Back",
    W - 2 * T + 2 * REB,
    H - 60 - REB,
    TB,
    origin=(T - REB, D, 60 + REB / 2),
    U=(1, 0, 0),
    V=(0, 0, 1),
    material="8 birch plywood",
    cut_id="B1",
)

# Dowel joints: face holes in the sides (inner face), edge holes in the horizontal boards.
for board, z_mid, v_off in ((top, H - T / 2, 0.0), (bottom, 60 + T / 2, 0.0), (shelf, SHELF_Z + T / 2, 20.0)):
    for v in dowel_v:
        if board is shelf and v < 20 + 37:
            v = 20 + 37
        left.drill(
            z_mid, v, DOWEL_D, FACE_DEPTH, face="B", purpose="dowel"
        )  # left side: inner face is +x = B
        right.drill(
            z_mid, v, DOWEL_D, FACE_DEPTH, face="A", purpose="dowel"
        )  # right side: inner face is -x = A
        board.edge_drill(0, v - v_off, (1, 0), DOWEL_D, EDGE_DEPTH, purpose="dowel")
        board.edge_drill(board.size[0], v - v_off, (-1, 0), DOWEL_D, EDGE_DEPTH, purpose="dowel")

# Back rebates along the back edge: sides (inner face) and top (underside) and bottom (top face).
left.pocket(60, D - TB - 0.5, H, D, REB, face="B", purpose="back rebate")
right.pocket(60, D - TB - 0.5, H, D, REB, face="A", purpose="back rebate")
top.pocket(0, D - TB - 0.5, inner, D, REB, face="B", purpose="back rebate")
bottom.pocket(0, D - TB - 0.5, inner, D, REB, face="A", purpose="back rebate")

# Cable hole: Ø60 through the back, 80 above the shelf, centred.
back.drill(back.size[0] / 2, SHELF_Z + T + 80 - (60 + REB / 2), 60, through=True, purpose="cable hole")

m.hardware = [
    {"name": "Dowels", "spec": "Ø8 × 35", "where": "all joints", "qty": 18},
    {"name": "Felt pads", "spec": "Ø20", "where": "under the sides", "qty": 4},
]
manifest = m.export(os.environ["WOODWORK_OUT"])
print(f"exported {len(manifest['panels'])} panels to {os.environ['WOODWORK_OUT']}")
