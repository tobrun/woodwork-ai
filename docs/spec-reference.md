# Closet spec reference

A closet is described by one JSON file, `spec.json`.
`woodwork.spec.parse_spec` validates it and reports errors with the field path, for example `columns[1].interior[0].z: expected a number`.
All values are millimetres.
Heights are measured from the finished floor.

## Example

```json
{
  "name": "Attic wardrobe",
  "width": 2300,
  "depth": 560,
  "ceiling": {"profile": [[0, 2400], [900, 2400], [2300, 1300]], "estimated": true},
  "top_clearance": 0,
  "plinth": {"height": 80, "setback": 50},
  "back_rebate": 8,
  "columns": [
    {"id": "A", "width": 800, "use": "Coats, dresses",
     "interior": [{"type": "shelf", "z": 2050, "fixed": true}, {"type": "rail", "z": 1980}],
     "fronts": {"doors": 2, "hinges": ["L", "R"]}}
  ],
  "site_notes": ["Check for pipes behind the left wall before fixing."]
}
```

The full version is `examples/attic-wardrobe/spec.json`; a flat-ceiling one is `examples/flat-wardrobe/spec.json`.

## Top level

| Field | Required | Default | Meaning |
|---|---|---|---|
| `name` | no | `"Closet"` | Title on the plan and in Blender. |
| `width` | yes | | Overall width along the wall, outside of the side panels. |
| `depth` | yes | | Overall depth from the wall to the face of the doors. |
| `ceiling` | yes | | Ceiling shape, see below. A plain number means a flat ceiling at that height. |
| `top_clearance` | no | `0` | Gap left between the ceiling and the top of the carcass. Use 15-20 with a scribed filler on uneven ceilings. |
| `plinth.height` | no | `80` | Height of the plinth. The bottom panel sits on it. |
| `plinth.setback` | no | `50` | How far the plinth front sits back from the carcass front. |
| `door_gap` | no | `3` | Gap between neighbouring fronts and around drawer fronts. |
| `hinge_gap` | no | `2` | Gap between the back of the doors and the carcass front edge. |
| `back_rebate` | no | `0` | Depth of the rebate the back panel sits in. `0` means the back is fixed onto the rear edges. |
| `sheet.length`, `sheet.width` | no | `2800`, `2070` | Raw sheet size. Every part must fit one sheet. |
| `materials` | no | see below | Overrides or additions, keyed by role. |
| `columns` | yes | | The compartments, left to right. Their widths must add up to `width`. |
| `site_notes` | no | `[]` | Free-text checks shown on the plan under "Check on site". |
| `room` | no | `true` | Draw wall, floor and ceiling in the Blender scene. |

### Ceiling

```json
"ceiling": {"profile": [[x0, h0], [x1, h1], ...], "estimated": false}
```

- `profile` is a polyline of `[x, height]` points with strictly increasing x, from the left end of the closet (x = 0) to the right.
  Between points the ceiling is straight.
  Before the first point and after the last point the ceiling stays flat at that point's height.
- A slope is two or three points, for example `[[0, 2400], [900, 2400], [2300, 1300]]`: flat for 900, then down to 1300 at the right end.
- `estimated: true` marks heights taken from a photo. The plan then warns that everything must be measured on site.

The top of the carcass follows the profile minus `top_clearance`.
On a sloped profile the top becomes several mitred boards, and partitions, doors and the back are cut to the slope.

### Materials

Roles and their defaults:

| Role | Default | Used for |
|---|---|---|
| `carcass` | 18 chipboard, oak décor | Sides, top, bottom, partitions, shelves, plinth rails |
| `back` | 8 HDF, oak décor | Back panels |
| `fronts` | 18 MDF, white matt | Doors, drawer fronts, plinth front |
| `drawer` | 16 chipboard, white | Drawer boxes |

Override any field: `"materials": {"fronts": {"name": "19 oak veneer MDF", "thickness": 19, "color": [0.6, 0.45, 0.3]}}`.
`color` is linear RGB 0-1, used for the Blender model.

## Columns

| Field | Required | Default | Meaning |
|---|---|---|---|
| `id` | no | `A`, `B`, ... | Short label used in part names and drawings. Must be unique. |
| `width` | yes | | Width measured between the centre lines of the panels on either side (the outer sides count from their outside face). |
| `use` | no | `""` | What it stores, shown on the plan. |
| `interior` | no | `[]` | Shelves, rails and drawers, see below. |
| `fronts.doors` | no | `1` | Number of doors over the column. `0` leaves it open. |
| `fronts.hinges` | no | `["L"]`, or `["L", "R"]` for two doors | Hinge side per door, `L` or `R`, seen from the room. |

### Interior items

```json
{"type": "shelf", "z": 1200, "fixed": false, "setback": 20}
{"type": "rail", "z": 1980, "diameter": 25}
{"type": "drawers", "count": 4, "top": 880}
```

- **shelf**: `z` is the height of the underside.
  `fixed: true` makes it a structural shelf, dowelled to both panels.
  Otherwise it sits on 5 mm shelf pins, with two extra pin positions above and below at 32 mm pitch.
  `setback` is how far the front edge sits behind the carcass front (default 20, use 40 for shoe shelves).
- **rail**: `z` is the centre of the hanging rail. Keep at least 40 between the top of the rail and the shelf above, for the hanger hooks.
- **drawers**: `count` equal drawers stacked from the bottom panel up to `top`, the underside of a fixed shelf that the engine adds over them.
  Do not list that cover shelf yourself.
  Fronts are full overlay and share the column's door line; doors above start at the cover shelf.
  Runner length is the longest standard length (250-600) that fits the inner depth.

## What the engine derives

You never specify these; they follow from the spec and appear in the plan:

- carcass depth = `depth` - front thickness - `hinge_gap`, and the inner depth in front of the back;
- side, partition and door heights from the ceiling profile, including the bevel angles at the slope;
- the back split into the fewest pieces that fit the sheet, with joints centred on partitions;
- every hole: dowels or confirmats per joint, shelf pin rows, hinge cups and mounting plates (staggered where two doors share a partition);
- hardware: hinges (full or half overlay, 2 to 5 per door by height), pins, dowels, confirmats, runners, rails, handles, wall anchors.
