# woodwork-ai

A Claude Code workspace that designs furniture with you and turns it into files a carpenter and a CNC machine can use.

You give it a photo of the room and a few measurements.
Claude proposes a closet, builds it in Blender so you can look at it from every side, and changes it until you are happy.
Then it writes a detailed building plan as an HTML page, plus a FreeCAD model with every board drilled and rebated, ready for the CNC machine.

For anything that is not a closet, describe the piece in plain language, and Claude writes the FreeCAD model and CNC files for it.

## What you get

For a closet (`projects/<name>/out/`):

- `renders/`: closed and open views of the 3D model, and `model.blend` to open in Blender.
- `plan/index.html`: the carpenter's building plan, with front elevations (closed and open), a section, drawings of the shaped parts, the cut list, hardware and construction notes.
- `plan/panels.html`: one machining sheet per panel, showing every hole, pocket and edge hole.
- `cutlist.csv` and `dxf/`: the cut list, and one DXF per part with machining on named layers.
- `cnc/`: the FreeCAD document, a STEP and DXF file per panel, and the assembly as STEP, STL and OBJ.

For a free-form piece: the same CNC set, generated from a short Python script.

## Setup

You need macOS with:

- [uv](https://docs.astral.sh/uv/) and Python 3.13 (uv installs it).
- [Blender](https://www.blender.org/) 5.x in `/Applications`.
- [FreeCAD](https://www.freecad.org/) 1.x in `/Applications`.
- [Claude Code](https://claude.com/claude-code).
- Optional, for the live 3D loop: the Blender MCP server and add-on, registered with Claude Code:

  ```bash
  claude mcp add --scope user blender -- uv --directory /path/to/blender_mcp/mcp run blender-mcp
  ```

  Without it, Claude renders headless and shows you images instead.

Then:

```bash
uv sync
uv run pytest          # includes real Blender and FreeCAD runs when they are installed
```

If Blender or FreeCAD live elsewhere, set `BLENDER_BIN` or `FREECAD_CMD`.

## Using it

Start `claude` in this folder and ask:

> Design a wardrobe for this attic room. The wall is 2.3 m, I want 56 cm deep, the ceiling is 2.4 m on the left and slopes down to 1.3 m on the right. [photo]

The **closet-planner** skill takes it from there:

1. It asks for any missing measurements, and what you want to store.
2. It writes `projects/<name>/spec.json` and checks it against the design rules.
3. It builds the closet in Blender and shows it to you.
4. You give feedback ("make the left column wider", "drawers instead of the lower rail") and it rebuilds, as many rounds as you like.
5. When you approve, it writes the building plan and the CNC files, and can publish the plan as a link for the carpenter.

For a CNC piece, ask for example:

> Make me a bedside table, 45 wide, 40 deep, 55 high, open front, one shelf, dowelled, with a cable hole in the back.

The **freecad-cnc** skill handles everything that is not a plain closet (a vanity, a mirror cabinet, a desk, a jig): it writes `projects/<name>/model.py`, runs it in FreeCAD, checks the panels against each other and against the room, renders the piece in its room, iterates with you and then writes the building plan and the CNC files.

## Command line

Everything Claude does is available directly:

```bash
uv run woodwork validate examples/attic-wardrobe/spec.json
uv run woodwork all      examples/attic-wardrobe/spec.json   # build, render, plan, cnc
uv run woodwork fc       examples/bedside-table/model.py -o examples/bedside-table/out
uv run woodwork preview  examples/bedside-table/out/assembly.obj examples/bedside-table/out/preview.png
uv run woodwork fc-plan  examples/bedside-table/out --rev A      # building plan for a free-form model
uv run woodwork fc-render projects/<name>/out                    # room render, needs Model.meta["scene"]
uv run woodwork --help
```

## How it works

One file is the source of truth: `spec.json` for a closet, `model.py` for a free-form piece.
A pure-Python engine (`src/woodwork/`, standard library only) turns the spec into boards with their machining and hardware, applying 32 mm system cabinet-making conventions and a set of design rules.
The same code runs inside Blender and FreeCAD, which build the 3D model and the CNC solids from it.
The HTML plan, cut list and DXF files are drawn from the same data, so they always agree.

## Documentation

- [CLAUDE.md](CLAUDE.md): architecture, conventions and commands, for Claude and for developers.
- [docs/spec-reference.md](docs/spec-reference.md): every field of a closet spec.
- [docs/design-rules.md](docs/design-rules.md): the checks every design must pass.
- [docs/cnc-conventions.md](docs/cnc-conventions.md): board frames, faces, machining and DXF layers.
- [docs/freeform-models.md](docs/freeform-models.md): the `model.py` path: panel API, checks, room render and building plan.

## Examples

- `examples/attic-wardrobe`: a 2.3 m wardrobe under a sloped attic ceiling, with hanging space, shelves, drawers and a shoe column.
- `examples/flat-wardrobe`: a 1.8 m bedroom wardrobe under a flat ceiling.
- `examples/bedside-table`: a free-form FreeCAD model written from a one-sentence request.
