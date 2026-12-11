# Design rules

`woodwork validate` runs these checks (`src/woodwork/rules.py`) on every design.
`build`, `plan`, `render` and `cnc` run them too, list the findings, and show them on the plan.

Severities:

- **error**: the closet cannot be built or will not work. Fix it before showing the design. Commands exit with code 1.
- **warning**: it works, but a carpenter would push back. Fix it, or explain the trade-off to the user.
- **info**: something to tell the client or verify on site.

## Fronts

| Code | Severity | Rule |
|---|---|---|
| `hinge-low-side` | error | A door under a slope must hinge on its high side. If the free edge is taller than the hinge edge, it swings into the lower ceiling. |
| `hinge-no-panel` | error | A door must hinge on an edge that has a side panel or partition behind it for the mounting plates. Two doors in one column must open away from each other (`["L", "R"]`). |
| `door-wide` | warning | Doors wider than 600 sag over time. Use two doors. |
| `door-narrow` | warning | Doors narrower than 250 look odd and leave little room for hinges and a handle. |
| `drawer-front-low` | error | Drawer fronts lower than 100. Use fewer drawers or raise the drawer block. |
| `drawer-box-low` | error | Drawer boxes lower than 60 inside. |

## Columns and shelves

| Code | Severity | Rule |
|---|---|---|
| `column-narrow` | warning | Less than 200 inside a column. |
| `shelf-span` | warning | 18 mm shelves spanning more than 900 sag. Add a partition or use a thicker board. |
| `shelf-above-top` | error | A shelf must fit under the top at both of its ends, with at least 30 to spare to tilt it in. |
| `shelf-gap` | warning | Less than 150 clear between two levels is not usable (drawer zones excepted). |
| `duplicate-cover-shelf` | error | A shelf is listed at the drawer `top`. The drawer block already adds that shelf. |

## Hanging

| Code | Severity | Rule |
|---|---|---|
| `rail-clearance` | error | Hanger hooks need at least 40 between the top of the rail and the shelf, top or ceiling above it. |
| `rail-drop` | warning | Less than 700 from the rail down to the next level is too short to hang anything useful. Shirts need about 900, coats and dresses 1500. |
| `hanger-depth` | warning | Hangers need about 520 of inner depth. |
| `depth-hangers` | warning | An overall depth under 550 is shallow for hanging clothes. 550-600 is usual. |

## Whole closet

| Code | Severity | Rule |
|---|---|---|
| `part-too-big` | error | Every part must fit on one raw sheet (`sheet`, default 2800 × 2070), either way round. |
| `too-low` | error | At the lowest point the carcass must have at least 300 above the bottom panel. |
| `ceiling-estimated` | info | The ceiling heights are estimates. Everything must be measured on site before cutting. |
| `scribe` | info | The carcass runs to the ceiling. Building it 15-20 short and scribing a filler hides an uneven ceiling. |

## Built into the engine

Some rules are not findings, because the engine applies them while building the parts:

- Adjustable shelves are 1 mm narrower per side than the gap, so they can be tilted in.
- Holes on the same panel never collide: joints shift by 32 or 64 when a shelf pin or plate is in the way, and shelf pins skip positions already taken. Opposite-face holes keep 2 mm of material between them.
- Hinge positions on a partition shared by two doors are staggered by at least 48, within 60 of the door ends.
- Hinge count follows door height: 2 up to 900, 3 up to 1600, 4 up to 2000, 5 above.
- The back is split into the fewest pieces that fit the sheet, with joints centred on a partition.

`tests/test_parts.py::test_machining_is_consistent` checks the collision rules on both example designs.
