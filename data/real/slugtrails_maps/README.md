# Maps — floor-plan geometry per scene

One folder per **floor / scene**. Recording IDs (`BE_0_0`, …) share a map via
`RECORDING.json` → `floor_stem` (e.g. `BE_0_0` → `maps/BE_0/`).

```
maps/
  README.md                 ← this file
  BE_0/
    SCENE.json              ← stem, recordings, file list
    walls.csv
    doors.csv
    …
  BE_1/
  …
```

| Stem | Building | Floor | Recordings in this release |
|------|----------|-------|----------------------------|
| `BE_0` | BE | 0 | `BE_0_0` |
| `BE_1` | BE | 1 | `BE_1_0` |
| `BE_2` | BE | 2 | `BE_2_0` |
| `E2_2` | E2 | 2 | `E2_2_0` |
| `E2_3` | E2 | 3 | `E2_3_0` |
| `PS_2` | PS | 2 | `PS_2_0` |

---

## Coordinate frame (all files)

**Every file in a scene folder is in the same 2D reference frame** (meters).  
`recordings/<id>/gt_aligned_device/ (and gt_aligned_camera/)` poses use that same frame: the factor-graph alignment
rotates/translates the Aria trajectory **into the floor plan**, not the other way around.

| Layer | Same frame? | Note |
|-------|-------------|------|
| Class CSVs (`walls`, `doors`, …) | Yes | One shared extract + one shared `origin_shift` |
| `wall_column_elevator.csv` | Yes | walls ∪ columns ∪ elevators (no re-origin) |
| `outline.json` | Yes | Built from wall geometry in that frame |
| `circulation.npz` | Yes | Raster of those segments; grid corner is padded, not a new origin |
| `gt_aligned_*` poses | Yes | Aligned **to** this floor-plan frame |

### Origin

1. Convert CAD (DXF) drawing units → **meters** (`$INSUNITS`, e.g. inches × 0.0254).
2. Take the axis-aligned bbox of lock layers `a-wall*`, `a-glaz`, `a-cols`.
3. Translate so that bbox’s **bottom-left** (min \(x\), min \(y\)) is **(0, 0)**.
4. Apply that **same** translation to every class CSV / derived layer.

So **(0, 0) = bottom-left of the floor-plan footprint** as defined by those CAD layers — not a survey marker, GPS point, or building entrance. Arbitrary but frozen per floor.

### Orientation (yaw / north)

**Orientation is the CAD drawing’s own axes — as drawn by the architect.**  
The extract does **not** rotate the plan to true north, magnetic north, or “building long axis = \(+x\)”. There is no rectification step in the shipped maps.

| Question | Answer |
|----------|--------|
| Extra rotation beyond CAD? | **No** — only unit scale + origin translation |
| Aligned to geographic north? | **No** (unless the DXF happened to be drawn that way) |
| How does GT match? | Factor-graph alignment estimates SE(2) that puts device poses into **this CAD frame** |

Plan \(+x\) / \(+y\) = DXF \(+X\) / \(+Y\) after the origin shift. Map files are 2D only; GT \(z\) is near floor height in the aligned trajectory.

### Circulation grid vs (0, 0)

`circulation_meta.json` → `x0`, `y0` (e.g. `(-1, -1)` on BE_0) is the **raster’s cell-(0,0) corner**, typically outline bbox min **minus 1 m pad**. Same meter frame:

```
x = x0 + (col + 0.5) * resolution_m
y = y0 + (row + 0.5) * resolution_m
```

---

## Files inside `maps/<stem>/`

### `SCENE.json`

Machine-readable index for the folder: `stem`, `building`, `floor`, `recordings`,
`coordinate_frame`, and `files` (basenames present).

### Class CSVs — line segments

Every `*.csv` below (except none — all class CSVs share this schema) is **headerless**.
Each row is one segment:

```
x1,y1,x2,y2
```

Load as shape `(N, 2, 2)`: `[[x1,y1],[x2,y2]]` per row. Skip short / non-numeric rows.

| File | Class | Role |
|------|-------|------|
| `walls.csv` | walls | Primary CAD wall segments |
| `doors.csv` | doors | Door openings (often treated as pass-through when open) |
| `windows.csv` | windows | Window openings |
| `columns.csv` | columns | Structural columns |
| `stairs.csv` | stairs | Stair footprints / openings |
| `elevators.csv` | elevators | Elevator shafts (treated as solid in many pipelines) |
| `half_walls.csv` | half_walls | Dual openings (low rails, partial walls; incl. former handrails) |
| `open_perimeter.csv` | open_perimeter | Unenclosed indoor–outdoor edge. Present on BE_1 only |
| `flor_other.csv` | flor_other | Other FLOOR-layer CAD kept as geometry |

**Not every class is present on every stem.** Missing file ⇒ empty class (0 segments).
`SCENE.json` → `files` lists what shipped.

### `wall_column_elevator.csv` (+ `_meta.json`)

Convenience **union** used as the default “solid walls” layer by several eval
pipelines:

- sources: `walls` ∪ `columns` ∪ `elevators`
- doors / windows stay in their own CSVs (openings)
- `wall_column_elevator_meta.json` records segment counts and source list;
  `csv` is always the sibling basename `wall_column_elevator.csv`

Prefer this file when you want **closed solids** without manually concatenating
class CSVs. Prefer class CSVs when you need semantics (door vs wall).

### `outline.json`

Building / floor **footprint** polygon(s) in plan meters.

| Key | Meaning |
|-----|---------|
| `exterior` | List of `[x, y]` vertices for the outer boundary (closed ring implied) |
| `holes` | List of hole rings (courtyards); each hole is a list of `[x, y]` |

Used for area stats and as an outdoor/indoor mask when rasterized.

### `circulation.npz` (+ `circulation_meta.json`)

0.1 m raster of walkable **circulation** (corridors / lobbies) and room labels,
aligned to the same meter frame.

**Arrays inside the `.npz`:**

| Key | Dtype / shape | Meaning |
|-----|---------------|---------|
| `circulation` | `uint8`, `(H, W)` | 1 = circulation free space (walkable halls) |
| `solid` | `uint8`, `(H, W)` | 1 = sealed solid (walls∪doors∪windows used when the mask was built) |
| `rooms` | `int32`, `(H, W)` | Per-cell room component id (≥3 for rooms; see builder labels) |
| `labels` | `int32`, `(H, W)` | Combined label grid (solid / circulation / room ids) |
| `pose_seeds_xy` | `float64`, `(N, 2)` | Seed poses (meters) used to flood circulation |
| `meta_json` | UTF-8 string | Same fields as `circulation_meta.json` |

**`circulation_meta.json` (and `meta_json`) fields:**

| Field | Meaning |
|-------|---------|
| `stem` | Floor stem |
| `resolution_m` | Cell size in meters (0.1) |
| `x0`, `y0` / `origin_xy` | World-meter coordinate of cell `(row=0, col=0)` corner |
| `width`, `height` | `W`, `H` of the grids |
| `sealed_classes` | CAD classes sealed as solid when building the raster |
| `n_circulation_cells`, `n_room_components`, `n_room_cells` | Counts |
| `seed_recordings` | Which sessions’ poses seeded the flood |

**Indexing:** cell `(row, col)` covers

```
x ∈ [x0 + col * resolution_m, x0 + (col + 1) * resolution_m)
y ∈ [y0 + row * resolution_m, y0 + (row + 1) * resolution_m)
```

In **1.1** the `circulation` array is a 0.1 m raster of `circulation_vector.geojson`. `solid` and `rooms` use the same grid. Room ids that fall inside the circulation mask are cleared. `circulation_meta.json` → `circulation_source` is `"vector"`.

### `circulation_vector.geojson`

Vector circulation in the same floor-plan meters. GeoJSON `FeatureCollection`: one `Polygon` feature per component. Holes are interior rings (column footprints and other cutouts). `properties.area_m2` is the polygon area with holes subtracted. The raster above is this file painted onto the `circulation.npz` grid.

### `circulation_preview.png`

Side-by-side figure for that floor. Left panel: vector circulation polygons. Right panel: the 0.1 m raster. Linework under the mask is the released class CSVs: walls, doors, windows, columns, stairs, elevators, half_walls, and `open_perimeter.csv` when that file is present. `flor_other.csv` and the `wall_column_elevator.csv` union are not drawn. The figure is a preview; `circulation_vector.geojson` and `circulation.npz` are the data.

---

## Typical consumers

| Goal | What to load |
|------|----------------|
| Draw / match walls | `walls.csv` or `wall_column_elevator.csv` |
| Semantic openings | `doors.csv`, `windows.csv` |
| Pose support / indoor mask | `outline.json`, `circulation_vector.geojson`, or `circulation.npz` → `circulation` |
| Align GT trajectory | Same meter frame as `gt_aligned_device/` / `gt_aligned_camera/` — no extra transform |

---

## Minimal load sketch

```python
import json
from pathlib import Path
import numpy as np

stem = "BE_0"
scene = Path("maps") / stem
meta = json.loads((scene / "SCENE.json").read_text())

def load_segments(path: Path) -> np.ndarray:
    rows = []
    for line in path.read_text().splitlines():
        parts = line.strip().split(",")
        if len(parts) < 4:
            continue
        try:
            x1, y1, x2, y2 = map(float, parts[:4])
        except ValueError:
            continue
        rows.append([[x1, y1], [x2, y2]])
    return np.asarray(rows, dtype=np.float64) if rows else np.zeros((0, 2, 2))

walls = load_segments(scene / "walls.csv")
wce = load_segments(scene / "wall_column_elevator.csv")
outline = json.loads((scene / "outline.json").read_text())
circ = np.load(scene / "circulation.npz")
# circ["circulation"], circ["solid"], …; grid origin in circulation_meta.json
```

