---
name: freecad-cnc
description: Turn a natural-language description of a panel-based piece of furniture or part (cabinet, shelf unit, table, box, drawer, jig) into a FreeCAD 3D model with every board machined (holes, pockets, rebates), exported as STEP, DXF and FCStd for a CNC machine. Use when the user describes something to make on the CNC, asks for a FreeCAD model, or wants CNC files for anything that is not a closet from a spec.
---

# FreeCAD CNC from natural language

You write a short Python script against `woodwork.fc`, run it headless in FreeCAD, inspect the result and iterate.
The script is the source of truth: `projects/<slug>/model.py`.
For closets designed with the closet-planner skill, use `woodwork cnc` instead; it already does this from the spec.

Read `docs/cnc-conventions.md` first; it defines the board frame, faces and DXF layers.
`examples/bedside-table/model.py` is a complete, tested example to copy from.

## 1. Pin down the request

From the description, settle these before writing code (ask in one AskUserQuestion round only for what you cannot sensibly default):

- overall size (W × D × H) and what fits inside;
- material and thickness per part (default 18 board, 8 back);
- joinery: dowels Ø8 (default), confirmat, screws, dominos, rebates, dados;
- anything the machine must cut: shelf pin rows, hinge cups, cable holes, handles, grooves;
- which faces are visible (holes go on hidden faces where possible).

Write the decisions at the top of `model.py` as the docstring, including the original request.

## 2. Write the model

```python
import os, sys
sys.path.insert(0, os.environ["WOODWORK_SRC"])
from woodwork.fc import Model

m = Model("Shoe rack")
side = m.panel("Side left", length=800, width=300, thickness=18,
               origin=(18, 0, 0), U=(0, 0, 1), V=(0, 1, 0), material="18 birch plywood", cut_id="S1")
side.drill(u=400, v=37, d=8, depth=12, face="B", purpose="dowel")       # face hole
shelf.edge_drill(u=0, v=37, direction=(1, 0), d=8, depth=25, purpose="dowel")  # into an edge
side.pocket(0, 282, 800, 300, depth=8, face="B", purpose="back rebate")  # rectangular pocket
back.drill(200, 150, d=60, through=True, purpose="cable hole")
m.hardware = [{"name": "Dowels", "spec": "Ø8 × 35", "where": "all joints", "qty": 16}]
m.export(os.environ["WOODWORK_OUT"])
```

Rules of thumb:

- Choose U and V so the board's long side is U and face A (the +N side, N = U × V) is the face you machine most. Write the frame choice in a comment for each group of panels.
- Use named constants for every dimension and derive positions from them. Never paste numbers that depend on each other.
- Shaped boards: pass `outline=[(u, v), ...]` (counter-clockwise) instead of length and width.
- Mating holes must line up in world space: a face hole at (u, v) on one board pairs with an edge hole on the other at the same world point. Compute both from the same constants.
- Keep 32 mm system values where they apply: hole rows 37 from the front edge, 32 pitch, Ø5 × 8 shelf pins, Ø35 × 13 hinge cups at 22.5 from the edge.
- Stay 2 mm clear between opposite-face holes (depth A + depth B ≤ thickness - 2).

## 3. Run and check

```bash
uv run woodwork fc projects/<slug>/model.py -o projects/<slug>/out
uv run woodwork preview projects/<slug>/out/assembly.obj projects/<slug>/out/preview.png
```

Then verify, in this order:

1. The command exits 0. `drill` raises when a hole falls outside its panel; fix the coordinates rather than the check.
2. `out/manifest.json`: every panel `valid: true`, sizes as intended, op counts as intended, volumes plausible (board volume minus holes and pockets).
3. Read `out/preview.png`: boards in the right place, no overlaps or gaps, through holes visible where expected. Each panel gets its own colour.
4. For tricky joints, open the panel DXF (`out/panels/<cut_id>_<name>.dxf`) or render a close-up to confirm holes sit on the right face.

## 4. Present and iterate

Show the user the preview, a short part list (cut ID, name, size, material, machining summary) and the hardware list.
Apply feedback by editing `model.py`, re-running, and re-checking.

## Deliverables in `out/`

- `<name>.FCStd`: the FreeCAD document, panels grouped by material, for CAM in FreeCAD.
- `panels/<cut_id>_<name>.step`: one solid per panel for CAM software.
- `panels/<cut_id>_<name>.dxf`: 2D per panel, outline plus machining on named layers (see `docs/cnc-conventions.md`), for nesting and drilling.
- `assembly.step`, `assembly.stl`, `assembly.obj`: the assembled piece.
- `manifest.json`: panels, sizes, ops, validity, volumes, hardware.
