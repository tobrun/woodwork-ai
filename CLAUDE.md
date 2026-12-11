# woodwork-ai

A workspace where Claude designs furniture together with a human and turns it into files a carpenter and a CNC machine can use.

There are two workflows, each with a skill:

- **closet-planner** (`.claude/skills/closet-planner`): photo + measurements → closet spec → live 3D model in Blender (Blender MCP) → feedback loop with the user → carpenter's HTML building plan + CNC files.
- **freecad-cnc** (`.claude/skills/freecad-cnc`): any panel-based piece that is not a plain closet (vanity, mirror cabinet, desk, wall-hung unit, jig) → a FreeCAD script (`model.py`) → checks against the room → room render → feedback loop → building plan + machined 3D panels (STEP, DXF, FCStd).

Pick the workflow by what the piece is, not by which skill was invoked: the closet spec only describes floor-standing closets on a plinth.

## Architecture

One source of truth per project, everything else is derived and never edited by hand.

```
spec.json ──► woodwork.parts.build_design() ──► Design (parts with machining ops + hardware)
                                                  │
        ┌──────────────┬──────────────┬───────────┼──────────────┬───────────────┐
   parts.json     Blender model   FreeCAD model   DXF per part   cutlist.csv   plan/index.html
 (interchange)   (blender_build)  (freecad_build)    (dxf)        (cutlist)   + panels.html (plan)
```

- `src/woodwork/` is **stdlib only** so the same code runs in system Python, Blender's Python and FreeCAD's Python. Never add a runtime dependency.
- `blender_build.py`, `blender_preview.py` and `freecad_build.py` are standalone scripts that run *inside* those apps. They read `parts.json`, never the spec.
- `fc.py` is the general FreeCAD panel API (`Model`, `Panel`, `dowel`, `spread`) used both by `freecad_build.py` and by hand-written `model.py` scripts. `Model.export` checks the model (holes that meet, boards that overlap, keep-clear zones) and writes `panels.json`, the interchange file of the free-form path.
- `blender_scene.py` (room render) and `plan/freeform.py` (building plan) read `panels.json`. They know no design: the room, the props and the texts come from `Model.meta` in the model script, design-specific drawings from `projects/<p>/plan.py`. See `docs/freeform-models.md`.
- Anything a second project would need goes into `src/woodwork/` with a test, not into a project script. Project scripts hold only what is specific to that piece.
- All design knowledge lives in `parts.py` (construction) and `rules.py` (checks). Drawings only read the Design.

## Conventions

- Units are millimetres everywhere. World frame: x along the wall (left to right, seen from the room), y = 0 at the wall and negative into the room, z up.
- Every part is a board: an outline in its own (u, v) plane, a thickness, and a frame (origin, U, V, N = U × V). Face A is the +N side, face B the other. Machining ops are stored in (u, v) on a face. See `docs/cnc-conventions.md`.
- Doors on a sloped ceiling always hinge on the high side. This is an error in `rules.py`, not a preference.
- A spec with ceiling heights from a photo must set `"estimated": true`; the plan then shows the "measure on site" warning.
- Never use the em dash. Use a plain dash.
- In long Markdown files, put each sentence on its own line.

## Commands

```bash
uv sync                                         # once
uv run woodwork validate projects/<p>/spec.json # design rules only
uv run woodwork build    projects/<p>/spec.json # parts.json, cutlist.csv, findings.json, dxf/
uv run woodwork render   projects/<p>/spec.json # headless Blender: renders/ + model.blend
uv run woodwork plan     projects/<p>/spec.json --rev A  # plan/index.html + plan/panels.html
uv run woodwork cnc      projects/<p>/spec.json # FreeCAD: cnc/ (FCStd, STEP, DXF, STL, OBJ, manifest)
uv run woodwork all      projects/<p>/spec.json # everything above
uv run woodwork mcp-snippet projects/<p>/spec.json  # code to paste into mcp__blender__execute_blender_code
uv run woodwork fc projects/<p>/model.py -o projects/<p>/out   # run a free-form FreeCAD script (exit 1 when a check fails)
uv run woodwork fc-render projects/<p>/out --samples 24        # room render from Model.meta["scene"]: out/renders/
uv run woodwork fc-plan projects/<p>/out --rev A               # generic plan: out/plan/index.html + panels.html
uv run woodwork preview projects/<p>/out/assembly.obj projects/<p>/out/preview.png
```

Outputs go to `<spec folder>/out/` (gitignored). Exit code 1 means rule errors or invalid solids, 2 means a bad spec.

Tool paths default to the macOS app bundles and can be overridden with `BLENDER_BIN` and `FREECAD_CMD`.

## Projects

Each client job lives in `projects/<slug>/`:

- `brief.md`: photo reference, measurements (marked measured or estimated), wishes, and a dated decision log of every feedback round.
- `photo.jpg` (or similar): the source photo, if provided.
- `spec.json` (closets) or `model.py` (free-form pieces): the source of truth. A free-form piece in a room may add `plan.py` for its dimensioned drawings.
- `out/`: generated, never edited.

`examples/` holds reference projects: `attic-wardrobe` (sloped ceiling, the original hand-made design), `flat-wardrobe` and `bedside-table` (a free-form `model.py`).
`projects/badkamer-spiegelkast` is the reference for a free-form piece built into a room (site checks, room render, `plan.py`).

## Quality bar

- Before showing a design to the user, `woodwork validate` must report no errors (closets) or `woodwork fc` must exit 0 (free-form).
- Rerun the model before rendering or planning: both read `out/`, and a stale folder shows the previous design.
- Look at every render and every generated page yourself before presenting it (Read the image, screenshot the HTML with headless Chrome). Fix anything that looks off.
- `uv run ruff check src tests examples && uv run ruff format --check src tests examples && uv run pytest` must pass. The Blender and FreeCAD integration tests skip when the apps are missing; run them when they are installed.
- When changing construction logic, keep `tests/test_parts.py::test_attic_*` green: those numbers come from the design a carpenter reviewed. Change them only on purpose and say why.

## Environment

- Blender 5.x at `/Applications/Blender.app`, with the Blender MCP add-on for live work (`mcp__blender__*` tools). Headless rendering works without the add-on.
- FreeCAD 1.x at `/Applications/FreeCAD.app`, used headless through `freecadcmd`.
- Python 3.13 via uv.
