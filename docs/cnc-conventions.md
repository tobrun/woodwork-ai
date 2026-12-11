# CNC conventions

How boards, faces and machining are described, and what the CNC files contain.
The same conventions are used by the closet engine (`woodwork.parts`) and by free-form FreeCAD scripts (`woodwork.fc`).

## Units and world frame

- Millimetres.
- Closets: x runs along the wall from left to right, seen from the room. y = 0 is the wall and y is negative into the room, so fronts face -y. z is up from the finished floor.
- Free-form models (`woodwork.fc`) should use the same frame, with fronts facing -y: the preview, the room render and the plan's front view look along +y. See `docs/freeform-models.md`.

## Board frame

Every part is a flat board:

- an **outline**: a polygon in the board's own (u, v) plane, counter-clockwise, usually starting at (0, 0);
- a **thickness** t;
- a **frame**: an origin and three unit vectors U, V and N = U × V.

A point (u, v, w) on the board is at `origin + u·U + v·V + w·N` in the world.
w = 0 is **face B**, w = t is **face A**.
So face A is the side N points to.

Frames the closet engine uses:

| Part | U | V | N (face A) |
|---|---|---|---|
| Sides, partitions | +z (up) | +y (towards the wall) | -x (left) |
| Bottom, shelves | +x | +y | +z (top face) |
| Mitred top boards | along the slope | +y | the slope normal (up and out) |
| Doors, drawer fronts, back, plinth front | +x | +z | -y or +y, see `parts.json` |

`parts.json` stores the frame of every part, so nothing has to be inferred.

## Machining operations

Stored per part as `ops`, in board coordinates:

| Kind | Fields | Meaning |
|---|---|---|
| `hole` | face, u, v, d, depth, through | Vertical hole into face A or B. A through hole goes all the way, whatever the face. |
| `pocket` | face, u, v, u1, v1, depth | Rectangular pocket from (u, v) to (u1, v1). Used for back rebates. |
| `edge_hole` | u, v, direction, d, depth | Horizontal hole entering the edge at (u, v) and running along `direction` (a unit vector in u, v), centred in the thickness. |

Every op also has a `purpose` (dowel, shelf pin, hinge cup, hinge plate, confirmat, back rebate, ...) and, for the closet engine, its world position for checks.

## Standard values (32 mm system)

| Feature | Value |
|---|---|
| Hole rows | 37 from the front edge and 37 from the back (in front of the rebate) |
| Shelf pins | Ø5 × 8, 32 pitch, nominal position plus 2 above and 2 below |
| Hinge cups | Ø35 × 13 on face B of the door, centre 22.5 from the hinge edge |
| Mounting plates | 2 × Ø5 × 10, 32 apart (±16), on the row 37 from the front |
| Dowels | Ø8; face holes 10 deep where holes come from both sides (partitions), 12 elsewhere; edge holes 25 deep |
| Confirmat | Ø7 through the outer side, Ø5 × 45 into the edge of the mating board |
| Back rebate | `back_rebate` deep, back thickness + 0.5 wide |

Holes on opposite faces at the same spot leave at least 2 mm of material.

## DXF files

One DXF (R12, mm) per part.
Coordinates are board (u, v) coordinates, seen from face A.
To machine face B, turn the board over; face B features are drawn where they are when looking through the board from face A.

| Layer | Content |
|---|---|
| `OUTLINE` | The cut outline, one closed polyline. |
| `A_DRILL_D{d}_Z{depth}` | Holes in face A, as circles. Example: `A_DRILL_D5_Z8`. |
| `B_DRILL_D{d}_Z{depth}` | Holes in face B. Through holes use depth = t. |
| `A_POCKET_Z{depth}`, `B_POCKET_Z{depth}` | Pockets, as closed rectangles. |
| `EDGE_DRILL_D{d}_Z{depth}` | Edge holes, as a line from the entry point along the hole for its depth. |
| `LABEL` | Cut ID, name and thickness. Not for machining. |

Layer names carry the tool and depth, so the CAM side can map layers straight to operations.

## Output files

From a closet spec:

- `out/dxf/<cut id>__<uid>.dxf`: one per part, written by `woodwork build`.
- `out/cnc/` from `woodwork cnc`, same as below.

From `woodwork cnc` or `woodwork fc`:

- `<name>.FCStd`: FreeCAD document, one solid per panel, grouped by material.
- `panels/<cut id>_<name>.step` and `.dxf`: one per panel.
- `assembly.step`: the assembled piece.
- `assembly.stl`, `assembly.obj`: meshes for previews (the OBJ keeps one group per panel).
- `manifest.json`: panels with cut ID, size, material, op counts, volume, validity and file names, plus hardware.

`cut id` groups identical parts (same outline, thickness, material and name), so a cut list line `S06 × 5` has five DXFs, one per physical part, because their machining can differ.
