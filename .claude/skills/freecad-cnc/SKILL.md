---
name: freecad-cnc
description: Design any panel-based piece that is not a plain closet (bathroom vanity, mirror cabinet, desk, sideboard, wall-hung unit, shelf unit, table, box, drawer, shaped panel, jig) as a Python model in FreeCAD with every board machined, check it against the room, render it in its room, and produce the carpenter's building plan plus STEP, DXF and FCStd for the CNC machine. Use when the user describes something to make on the CNC, asks for a FreeCAD model, wants furniture that the closet spec cannot express, or gives feedback on a project that has a model.py.
---

# Free-form furniture and CNC from natural language

You write a Python script against `woodwork.fc`, run it headless in FreeCAD, look at the result and iterate with the user.
The script is the source of truth: `projects/<slug>/model.py`.
For a closet that fits `spec.json`, use the closet-planner skill instead.

Read `docs/freeform-models.md` (the API, the checks, the room render and the plan) and `docs/cnc-conventions.md` (board frame, faces, DXF layers) before writing code.
Copy from `examples/bedside-table/model.py` for a free-standing piece and from `projects/badkamer-spiegelkast/` for a piece built into a room.

## 1. Intake

1. Find the real inputs.
   Look at every attached image and say what each one is.
   If an attachment is clearly unrelated, or the user mentions a sketch you were not given, look for recent photos in `~/Downloads` before asking.
   A hand sketch with dimensions beats a photo: read every number on it and note what each one measures.
2. For a piece in a room, collect: the wall length and the reference point it was measured from, ceiling or roof line, floor level the heights were taken from (bare screed or finished floor), neighbours (door swing, bath, window, radiator) and every service point with x and z (water supply, waste, sockets, switches, light point).
3. Settle the design questions in at most two AskUserQuestion rounds, recommended option first: what the piece is made of (units, doors or drawers, open or closed), where it starts and ends, and how it meets a sloped ceiling.
   Default everything else and say what you assumed.
4. Create `projects/<slug>/`, copy the photos into `photos/` with descriptive names, and write `brief.md` in the user's language: a measurement table (each row marked measured, estimated or assumed), the wishes, the assumptions and an empty dated "Decisions" log.

## 2. Write the model

- World frame: x right, y = 0 at the wall and negative into the room, z up, x = 0 at a point the carpenter can find. Fronts face -y.
- Start with the site constants and declare every obstacle with `m.keep_clear_cylinder` or `m.keep_clear_box` before designing around it.
- Named constants for every dimension, positions derived from them. Never paste a number that depends on another.
- Write small local helpers for the board orientations you use (an upright along y, a flat board, a front) and say in a comment which way face A looks for each.
- Joints: `dowel(face_board, edge_board, world_point)` with `spread()` for the spacing. Never compute the two holes of a joint separately.
- Locate hinge plates, shelf pins and rails from world heights with `panel.local()`.
- 32 mm system where it applies: rows 37 from the front edge, 32 pitch, Ø5 × 8 shelf pins, Ø35 × 13 cups 22.5 from the edge.
- Boards with a bevel or mitre: `Panel(world_profile=..., y_range=...)`. Add a note with the angle for the saw.
- Same piece of wood, same `cut_id`. Derive hardware quantities by counting ops.
- Add the design's own checks at the end (inside the niche, under the roof line with clearance) with `panel.bbox()`.
- Fill `m.meta["scene"]` (room, props, open state, shots) and `m.meta["plan"]` or the dims a project plan needs.

Defaults a carpenter accepts:

| Piece | Defaults |
|---|---|
| Carcass | 18 board, Ø8 × 35 dowels, 8 back in a rebate or screwed on, 3 mm gaps between fronts |
| Drawers | 15 birch plywood boxes, Ø6 dowels, 8 bottom in a groove, side-mounted full-extension runners (12.75 per side), runner length 50 less than the clear depth |
| Wet rooms | moisture-resistant MDF lacquered on every face and edge, solid wood tops sealed and screwed through oversize holes (never glued), sanitary sealant at the wall |
| Vanity | worktop top at 780-800 with vessel bowls (850-900 with inset bowls), 480-520 deep, wall-hung on rails with the underside at 250-300, no back, a service void behind the drawers, a U cutout in the drawer under each trap |
| Mirror cabinet | 120-160 deep, underside 1150-1250, doors 20 below the carcass as a finger grip, mirror glued on an 18 door, door on a sloped side hinges on the high side |
| Wall-hung | hanging rails screwed through the back, anchors chosen for the wall, the largest panel must fit the stairs |

## 3. Run, check, look

```bash
uv run woodwork fc projects/<slug>/model.py -o projects/<slug>/out
uv run woodwork fc-render projects/<slug>/out --samples 24
```

1. `woodwork fc` exits 0.
   It exits 1 when a hole falls outside its panel, holes meet, boards overlap, a board is in a keep-clear zone or one of your own checks fails.
   Fix the design, not the check.
2. `out/manifest.json`: panel count, sizes and op counts as intended.
3. Read every render: nothing floating or intersecting, fronts aligned, the room around it right, the open shot shows drawers and doors moving the right way.
   Without a room, `uv run woodwork preview <out>/assembly.obj <out>/preview.png` is enough.

## 4. Present and iterate

Present in the user's language: what goes where, the key heights and widths, what you assumed, and the render paths.
End by asking for feedback.
For each round: change `model.py`, add a dated line to the Decisions log in `brief.md`, rerun the model (always before rendering), re-render, and show what changed.
A change request can break a check elsewhere (a cabinet that moves over a switch); the checks tell you, so resolve it in the same round and explain the trade-off.
Never produce the plan before an explicit approval.

## 5. Building plan and CNC files

1. `uv run woodwork fc-render projects/<slug>/out` at full quality.
2. Free-standing piece: `uv run woodwork fc-plan projects/<slug>/out --rev A`.
   Piece in a room: write `projects/<slug>/plan.py` with the dimensioned elevations and a section on top of `woodwork.plan.freeform` (see the docs), and run it with `uv run python`.
   Every site assumption becomes a numbered site check.
3. Screenshot `out/plan/index.html` and `out/plan/panels.html` with headless Chrome, cut the image into tiles and Read every tile.
   Check: dimensions legible and not overlapping, labels not on top of lines, every cut ID has a sheet, singular and plural right, nothing clipped.
4. Run `uv run ruff format` and `uv run ruff check` on the project folder.
5. Tell the user what is in `out/`, which site checks matter most, and offer to publish the plan (`plan/index.html`, `plan/panels.html`, `plan/renders/*`, relative paths kept) as an artifact.

## Deliverables in `out/`

- `<name>.FCStd`: the FreeCAD document, panels grouped by material, for CAM in FreeCAD.
- `panels/<cut_id>_<name>.step` and `.dxf`: one solid and one 2D drawing per panel, machining on named layers.
- `assembly.step`, `assembly.stl`, `assembly.obj`: the assembled piece.
- `manifest.json` and `panels.json`: panels, sizes, ops, validity, volumes, hardware, frames.
- `renders/`, `scene.blend`, `plan/index.html`, `plan/panels.html`.
