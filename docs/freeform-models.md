# Free-form models

Everything that is not a closet from a `spec.json` is a free-form model: a Python script against `woodwork.fc` that is the source of truth for the piece.
This covers bathroom vanities, mirror cabinets, desks, sideboards, wall-hung units, shaped panels and jigs.
The script lives in `projects/<slug>/model.py` and is run with `woodwork fc`.

```
model.py ──► woodwork fc ──► out/  FCStd, assembly.step/.stl/.obj, panels/*.step + *.dxf
                                   manifest.json   sizes, op counts, validity, volumes
                                   panels.json     every panel with frame, ops, exact bbox + Model.meta
                                        │
                        ┌───────────────┴────────────────┐
                 woodwork fc-render                 woodwork fc-plan (or a project plan.py)
                 out/renders/*.png, scene.blend     out/plan/index.html + panels.html
```

## World frame

x runs to the right seen from the front, y runs away from the viewer, z is up.
Fronts therefore face -y, which is what `woodwork preview`, `woodwork fc-render` and the plan's front view expect.
A piece on a wall uses the closet frame: y = 0 at the wall and negative into the room.
A free-standing piece may put y = 0 at its front instead, as the bedside table example does.
For a piece on a wall, put x = 0 at a fixed point of the room that the carpenter can find (a corner, the edge of a door opening) and z = 0 at the floor level the heights were measured from.
Say in the docstring which floor that is: bare screed and finished floor differ by 10 to 20 mm.

## The API in one page

```python
import os, sys
sys.path.insert(0, os.environ["WOODWORK_SRC"])
from woodwork.fc import Model, Panel, dowel, spread

m = Model("Hall cabinet")
side = m.panel("Side left", 700, 350, 18, origin=(18, 0, 0), U=(0, 0, 1), V=(0, -1, 0), cut_id="S1")
```

- `m.panel(name, length, width, thickness, origin, U, V, material, cut_id, outline)` adds a board.
  `outline=[(u, v), ...]` (counter-clockwise) replaces length and width for a shaped board.
- `m.add(Panel(..., world_profile=[(x, z), ...], y_range=(y0, y1)))` adds a board whose section is not a rectangle: a mitred top under a roof slope, a side with a bevelled edge.
  The profile is the board seen from the front, extruded along y.
- `panel.drill(u, v, d, depth, face, through, purpose)`, `panel.edge_drill(u, v, direction, d, depth, purpose)` and `panel.pocket(u0, v0, u1, v1, depth, face, purpose)` add machining.
  They raise when the operation falls outside the board.
- `dowel(face_board, edge_board, world_point, d, face_depth, edge_depth)` drills both halves of a dowel joint from one world point on the joint plane.
  It raises when the point is not on a face of the first board and in the middle of an outer edge of the second.
  Always use it for dowels: two hand-computed holes drift apart the first time a dimension changes.
- `spread(start, end, n, inset)` gives n positions along an edge, the outer two `inset` from the ends.
- `panel.local(world_point)` converts to (u, v, w), for hinge plates, shelf pins and anything else located from the room.
- `panel.bbox()` is the exact world bounding box of the machined board.
  FreeCAD's plain `BoundBox` is loose around drilled holes and gives false alarms; never use it for a check.
- `panel.notes.append("...")` puts a note in the cut list and on the panel sheet.
- `m.hardware = [{"name", "spec", "where", "qty"}, ...]`: derive every quantity by counting ops, never by hand.

Give boards that are the same piece of wood the same `cut_id`, also when their drilling is mirrored.
The plan refuses a cut ID that is used for two different sizes.

## Checks

`m.export(out)` runs `m.check()` first and stops with a list of problems:

- holes from opposite faces that would meet inside the board, and holes that overlap on one face;
- two boards that occupy the same space (more than 5 mm³);
- a board inside a keep-clear zone.

Declare the room's obstacles as keep-clear zones as soon as they are known, before designing around them:

```python
m.keep_clear_cylinder("the waste", (WASTE_X, 0, WASTE_Z), (0, -1, 0), 40, 95)   # pipe stub with its fitting
m.keep_clear_box("the switches", (x0 - 30, -150, z0 - 30), (x1 + 30, 0, z1 + 30))
```

Checks that only this design has (stay under a roof line, stay between a door and a bath) go in the script as plain `raise ValueError` after the panels are built, using `panel.bbox()`.
A failed check makes `woodwork fc` exit 1 and leaves the output folder untouched.
Fix the design, not the check.

## Model.meta

`m.meta` is a free dictionary that is written into `panels.json`.
Three keys have a meaning:

### `meta["scene"]`: the room render

`woodwork fc-render <out>` renders every shot to `out/renders/<name>.png` with Cycles and saves `out/scene.blend`.
All numbers are millimetres in the model's world frame.

```python
m.meta["scene"] = {
    "props": [
        {"kind": "box", "name": "Floor", "min": (x0, y0, z0), "max": (x1, y1, z1), "look": "floor"},
        {"kind": "prism", "name": "Wall", "profile": [(x, z), ...], "y": (0, 100)},          # x-z profile along y
        {"kind": "cone", "name": "Bowl", "at": (x, y), "z": (z0, z1), "r": (r_bottom, r_top), "look": "ceramic"},
        {"kind": "cone", "axis": "X", "at": (y, z), "z": (x0, x1), "r": (6, 6), "look": "black",
         "parent": "Drawer front upper left"},                                               # moves with that panel
    ],
    "lights": [{"at": (200, -2400, 2400), "target": (1000, 0, 1100), "power": 60, "size": 2000}],
    "materials": {"18 MR MDF, lacquered": "lacquer"},        # optional: panel material -> look
    "open": [
        {"names": ["Drawer front upper left", ...], "move": (0, -300, 0)},
        {"names": ["Door 1", "Mirror 1"], "pivot": (x, y), "angle": -100},                   # about a vertical axis
    ],
    "shots": [
        {"name": "closed", "at": (150, -2600, 1550), "target": (1000, 0, 1150)},
        {"name": "front", "at": (1000, -2700, 1250), "target": (1000, 0, 1250), "ortho": 3300},
        {"name": "open", "at": (150, -2600, 1750), "target": (1000, 0, 1100), "open": True},
    ],
}
```

- Looks: `wall`, `floor`, `ceramic`, `basin`, `black`, `chrome`, `plate`, `mirror`, `glass`, `oak`, `walnut`, `birch`, `lacquer`, `white`, `mdf`, or `{"color": [r, g, b], "rough": 0.5, "metal": 0}`.
- Panels are coloured from a word in their material string (`oak`, `birch`, `lacquered`, `mirror`, ...), so name materials the way the carpenter orders them.
- Model the room from the same constants as the checks: the wall with its openings, the ceiling or roof line, the neighbours (bath, radiator, window), and the things the user asked about (switches, sockets).
  Make roof, ceiling and side walls thin skins (2 mm): a thick slab shows as a black band in an orthographic front shot.
- Keep the lights modest (40 to 80 W key, 10 to 20 W fill, world 0.25): a white room overexposes quickly.
- `--samples 24` is enough for a look during iteration; the default 96 is for the plan.

### `meta["plan"]`: texts for the generic plan

```python
m.meta["plan"] = {
    "label": "Building plan · hall cabinet",
    "intro": "One paragraph that says what the piece is.",
    "status": "For construction after the site checks.",
    "site_checks": ["Wall: check what it is made of before choosing the anchors.", ...],
    "notes": ["Glue and dowel the bottom between the sides ...", ...],
    "groups": [["Carcass", ["S", "H"]], ["Doors", ["D"]]],   # cut-list groups by cut ID prefix
    "captions": {"closed.png": "Closed.", "open.png": "Doors open."},
}
```

### Anything else: numbers for a project plan script

Put the dimensions and site measurements a drawing has to label in `meta` (for example `meta["dims"]` and `meta["site"]`), so the plan never repeats a number from the model.

## The building plan

`woodwork fc-plan <out> --rev A` writes `out/plan/index.html` and `out/plan/panels.html`: title block, site checks, renders, a front and side view with the overall size, every shaped part with its edge lengths, the grouped cut list with sheet estimate, hardware, construction notes and one machining sheet per cut ID.

That is enough for a free-standing piece.
A piece that is built into a room needs dimensioned drawings that only make sense for that design: an elevation with the room around it, the interior with the pipes, a section.
Write those in `projects/<slug>/plan.py` and let the shared module do the rest:

```python
from woodwork.plan import freeform
from woodwork.plan.drawings import hdim, vdim, poly, rect, line, text, circle, svg
from woodwork.plan.freeform import Drawing, front, cut_span

model = freeform.load(OUT)                      # panels with .lo/.hi (exact bbox), .size, .ops, .cut_id
elevation = svg(viewbox, "".join(body), "dwg")  # drawn from model.panels and model.meta only
index, sheets = freeform.render(model, rev, drawings=[Drawing("Front elevation", html, nav="Front")],
                                site_checks=[...], notes=[...], groups=[...], shaped=["D4", "V3"])
freeform.write(model, index, sheets)
```

`projects/badkamer-spiegelkast/plan.py` is a complete example with two elevations and a section.
`front(panel)` gives the panel as an x-z polygon, `cut_span(panel, x)` the y extent where a section plane cuts it.

Rules for the drawings:

- Draw only from `model.panels` and `model.meta`. A number typed into the plan script will be wrong after the next feedback round.
- Dimension from the room's reference point, the way the carpenter will measure on site.
- Every site assumption that the design depends on becomes a numbered site check with the number in it.
- The plan is in English unless the user asks otherwise; ask before the first revision goes to a carpenter who reads another language.

## Reviewing

Look at everything before the user does.

```bash
uv run woodwork preview projects/<slug>/out/assembly.obj projects/<slug>/out/preview.png   # quick, no room
uv run woodwork fc-render projects/<slug>/out --samples 24
"/Applications/Google Chrome.app/Contents/MacOS/Google Chrome" --headless --disable-gpu --hide-scrollbars \
  --screenshot=<scratch>/plan.png --window-size=1400,9500 file://$PWD/projects/<slug>/out/plan/index.html
```

A full-page screenshot is too tall to read in one image.
Cut it into tiles of about 1900 px with `uv run --with pillow python` (not `sips`, which repeats tiles) and Read each tile.
Rerun the model before rendering: the render and the plan read `out/`, so a stale folder gives a picture of the previous design.
