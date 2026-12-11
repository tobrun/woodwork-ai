---
name: closet-planner
description: Design a built-in closet or wardrobe from a photo and measurements, show it as a 3D model in Blender, iterate with the user, then produce the carpenter's HTML building plan and the CNC files. Use when the user wants a closet, wardrobe, cupboard or storage wall designed for a room, uploads a room photo with dimensions, or gives feedback on a closet design in projects/.
---

# Closet planner

Turn a photo and a few measurements into a buildable closet, with the user in the loop.
The spec (`projects/<slug>/spec.json`) is the only thing you edit.
Everything else (3D model, plan, cut list, CNC files) is generated from it.

Read `docs/spec-reference.md` before writing a spec and `docs/design-rules.md` before arguing with a rule.

## 0. Is it a closet?

The spec describes a floor-standing closet on a plinth: columns between partitions, shelves, rails, drawers and doors, under a flat or sloped ceiling.
Anything else is a free-form model, and the freecad-cnc skill has the full workflow for it (same intake, 3D, feedback loop and building plan):

- a bathroom vanity, a mirror cabinet, anything wall-hung or with a worktop;
- a desk, a sideboard, a TV unit, a bench, a bed;
- a piece that has to dodge pipes, switches or a window inside its own volume;
- a set of two pieces that belong together.

Decide this before asking the user anything, and switch skills without making it the user's problem.
Do not bend a spec into something it cannot express.

## 1. Intake

1. Look at every attached image and say what each one is.
   If an attachment is clearly unrelated, or the user mentions a sketch you were not given, look for recent photos in `~/Downloads` before asking.
   A hand sketch with dimensions beats a photo: read every number on it and note what each one measures.
   Then study the room: wall length, ceiling shape (flat, one slope, knee wall, dormer), skirting boards, sockets, radiators, pipes, windows, door swing into the space.
2. Collect measurements. You need at least:
   - the closet width (along the wall) and the depth;
   - the ceiling height at the left and right end, and for a slope where it starts (x) and the height at the low end;
   - obstacles with their position.
3. Ask for missing essentials with AskUserQuestion, in one round, with the recommended option first.
   Answer in the user's language from here on; the spec, the code and the plan stay in English unless the user asks otherwise.
   If the user cannot measure now, estimate from the photo, say so, and set `"ceiling": {"estimated": true}`.
4. Ask what will be stored (long coats, shirts, folded clothes, shoes, bags, bedding) unless the user already said.
   This drives the column layout.
5. Create `projects/<slug>/`, copy the photos in, and write `brief.md` with: measurements (each marked measured or estimated, and from which floor level and reference point), storage wishes, obstacles, and an empty "Decisions" log.

## 2. First design

Write `spec.json`. Good defaults that a carpenter accepts:

- Depth 560-600 for hanging, 350-400 for shelves only. Doors 18 MDF, carcass 18 chipboard, back 8 HDF in an 8 mm rebate.
- Column widths 400-600 per door; two doors for 700-1000. Put tall hanging under the high ceiling, shelves and drawers under the low end.
- Rails 60-80 below the shelf above them. Long hanging needs about 1500 clear below the rail, shirts about 900, so two rails stack in 2000+.
- Drawers at the bottom, 3-4 of them, top 700-900.
- Doors hinge on the high side of a slope. On a flat ceiling, pairs open L/R from the middle.
- `top_clearance` 15-20 when the ceiling is uneven (scribed filler), 0 to run to the ceiling.

Run `uv run woodwork validate projects/<slug>/spec.json` and fix every error before showing anything.
Treat warnings as questions to answer, either by changing the design or by explaining the trade-off to the user.

## 3. Show it in 3D

Preferred: build live in the user's Blender through the MCP, so they can orbit it themselves.

1. `uv run woodwork build projects/<slug>/spec.json`
2. `uv run woodwork mcp-snippet projects/<slug>/spec.json` prints Python.
   Run it with `mcp__blender__execute_blender_code`.
   It builds the scene "Woodwork: <name>" (other scenes are left alone), renders closed and open views into `out/renders/`, and switches the user's viewport to the closet camera in Rendered shading.
3. Check the result with `mcp__blender__get_screenshot_of_window_as_image` and Read the two renders.
4. To show the interior live, run the snippet's first two lines, then `ns["_STATE"]["scene"] = "Woodwork: <name>"` and `result = ns["show"](fronts=False)`. Use `fronts=True` to close it again.

Fallback when Blender is not running with the add-on: `uv run woodwork render projects/<slug>/spec.json` (headless, about 3 s), then Read `out/renders/render_closed.jpg` and `render_open.jpg`.

Look at the renders yourself before presenting: proportions, door lines, handles, slope, nothing floating or intersecting.
Then present the design to the user in a short message:

- the column layout (what goes where, widths);
- the key heights (rails, shelves, drawers);
- any warnings or info findings, in plain words;
- where to look: the Blender window, or the render paths.

End by asking for feedback.

## 4. Iterate

For each round of feedback:

1. Translate the feedback into spec changes. Ask only if it is genuinely ambiguous.
2. Add a dated line to the Decisions log in `brief.md` (what changed and why).
3. Validate, rebuild and re-render exactly as in step 3. The MCP snippet replaces the scene contents, so camera and lights stay consistent between rounds.
4. Show what changed, not the whole design again.

Repeat until the user approves.
Never jump to the plan before an explicit approval.

## 5. Building plan and CNC files

1. `uv run woodwork render projects/<slug>/spec.json` (if the last renders came from the live session, this refreshes them headless with the final spec).
2. `uv run woodwork plan projects/<slug>/spec.json --rev A` writes `out/plan/index.html` (the carpenter's plan: elevations, section, shaped parts, cut list, hardware, construction notes) and `out/plan/panels.html` (per-panel machining sheets).
   Bump `--rev` for every version the carpenter receives.
3. Review both pages yourself: screenshot them with headless Chrome and Read the images.
   ```bash
   "/Applications/Google Chrome.app/Contents/MacOS/Google Chrome" --headless --disable-gpu --hide-scrollbars \
     --screenshot=/path/to/scratch/plan.png --window-size=1280,9000 file://$PWD/projects/<slug>/out/plan/index.html
   ```
   A full page is too tall to read as one image: cut it into tiles of about 1900 px with `uv run --with pillow python` and Read every tile.
   Check that dimensions are legible and not overlapping, that every cut-list ID has a drawing, and that the findings block matches the spec.
4. `uv run woodwork cnc projects/<slug>/spec.json` writes `out/cnc/`: an `.FCStd` with every panel, `panels/*.step` and `panels/*.dxf` per panel, the assembly as STEP, STL and OBJ, and `manifest.json`.
   The command fails if any solid is invalid.
   Optionally `uv run woodwork preview projects/<slug>/out/cnc/assembly.obj projects/<slug>/out/cnc/preview.png` and look at it.
5. Offer to publish the plan as an artifact so the user can send the carpenter a link: publish `out/plan/index.html`, `out/plan/panels.html` and the `out/plan/renders/*` files with their relative paths kept.

## Things to tell the user

- When heights are estimated: everything must be measured on site before cutting; the plan says so in red.
- The cut list gives finished sizes. The DXF files are per part, named `<cut id>__<uid>.dxf`, with layers explained in `docs/cnc-conventions.md`.
- Hardware quantities (hinges, pins, dowels, runners) are in the plan.
