# Rendering and shipping

## `scripts/stack.py`

Run `uv run "$SKILL/scripts/stack.py" obj_slices.png` beside the project inputs. Use `--help` for all options, `-o OUTDIR` to choose a folder, and `--all` for a 16-direction sheet, turntable GIF and VOX in addition to the defaults.

| output | what |
|---|---|
| `NAME.glb` | A single nonempty pose exports as a solid mesh with a nearest-sampled embedded palette texture. Y is up and +Z faces forward. Scale defaults to 16 art pixels per metre. Use `--height M` to set height in metres or `--ppm N` to set density. The JSON reports `mesh_size_m` in width, depth, height order. The origin is the footprint centre at ground level. Material preview in Blender shows the unlit palette. Use an orthographic game camera and a low-resolution viewport for screen-sized pixels. |
| `NAME.obj` | The same mesh as Wavefront OBJ, with `NAME.mtl` and `NAME_palette.png` beside it (keep the three files together). For tools without glTF import. `--no-obj` skips it. |
| `NAME_preview.png` | always written. Labelled turns of 0, 45, … 315° (0° = front toward the camera; with `--frames`, one row of 8 turns per frame for the first 12 frames). Bottom row: flat front, side (front to the left), back and top views, an exploded stack, and 1:1 light/dark delivery-size swatches. |
| `NAME_dirsN.png` | N facings, up to 8 per row, transparent, no shadow. Facing i points i·360/N° **clockwise from right** (screen y down). With `--frames`: one row per facing, one column per frame. Cell size is in the JSON. |
| `NAME_normals.png` | `--normals`: matching 3D Sobel outward normal-map slice strip (`slices` & `frames` metadata embedded) for 2D dynamic lighting shaders. |
| `NAME_emissive.png` | `--emissive`: matching auto-detected emissive accent mask slice strip (headlights, lamps, screens; excludes dominant body colours). |
| `NAME_turntable.gif` | `--gif` renders one turn in 48 frames for one pose or 96 frames while sampling animated poses at `--fps`. Each frame lasts 60 ms. |
| `NAME_animation.gif` | `--gif-angle DEG` selects a fixed view and plays one complete pose cycle at `--fps` (default 8, maximum 50 for browser playback). Use 0 for front, 90 for nose left, 180 for back or 270 for nose right. GIF delays round to centiseconds. Combine with `--gif` or `--all` to write both GIFs. |
| `NAME_viewer.html` | Offline viewer with Turntable, Slice scan and Exploded modes. Drag to rotate, Shift+drag to move the light, or export 16 directions. **Record 360°** captures a turn as WebM or MP4 where available. Use `--no-viewer` to skip. |
| `NAME.vox` | MagicaVoxel model, surface voxels only, at most 256 per side (`NAME_fK.vox` per frame). MagicaVoxel opens it directly; Blender and Godot need an importer add-on. |

## Inspect the export

- **GIF paths.** For a single GIF, read `files.gif` in the JSON. When you request both, `files.gif` points to the turntable and `files.animation_gif` points to the fixed view.
- **Counts and colours.** `save_sheet` writes slice and frame counts and the optional silhouette colour into the PNG. For untagged sheets specify `--count H` or `--slice-width W` and use `--frames F` for multiple poses. The renderer rejects arguments that conflict with the sheet. `--outline auto` restores the saved colour on 2D output. Use `--outline none` to disable it or `--outline '#rrggbb'` to override it. GIFs use `--bg` and include a shadow unless you pass `--no-shadow`.
- **Viewer.** Open the exported HTML or drop a PNG on `assets/viewer.html`. **Fit** adapts to the stage until you adjust Zoom manually. Pause the turntable to hold an angle, drag **Frame** to inspect one pose and use **Animate** to resume pose playback. Compare **Light** on and off to separate simulated highlights, shadows and glow from actual voxel paint.
- **Recording.** A turn takes about five seconds and includes whole animation cycles. The viewer asks before recording a cycle longer than ten seconds. Uncheck **Animate** for a five-second turn of the current pose. **Stop and save** downloads a partial turn. **Cancel** discards it.
- **Warnings.** Review empty layers, soft transparency, disconnected components, thin parts, palette size and proportions. `missed_slices` lists occupied layers that disappear entirely at a sampled angle. The renderer checks all poses at the eight preview angles, including poses after the first 12, plus any frames rendered for GIFs or direction sheets. Small details on a visible layer can still disappear. Check the eyes and gear in the exported game frames. A `decal` with `depth=2` or a thicker post in a separate 2D copy may help.

## Exact render math (to reimplement or debug)

The renderer works backwards from each screen pixel to a slice pixel:

- **Canvas.** For a W×D slice, diag = ceil(√(W² + D²)) + 2. A slice draws into a box diag wide and gh = ceil(diag·squash) tall. The stack's canvas is that box plus round((H−1)·spacing) px of lift, plus padding.
- **Sampling.** For a screen pixel at offset (px, py) from the slice centre, with py already divided by squash:
  - sx = floor(px·cos t + py·sin t + W/2)
  - sy = floor(−px·sin t + py·cos t + D/2)

  t is the turn: positive turns are clockwise on screen.
- **Layer order.** Slice z is drawn round(z·spacing) px higher, with later slices drawn over earlier ones.
- **Outline.** Applied once to the finished image: every empty pixel 4-adjacent to the object gets the outline colour.
- **Shadow.** Slice z's coverage is offset (0.5·z, 0.5·z·squash) px, and transparent pixels under it get black at alpha 70.

For pixel comparisons with `stack.py --dirs 16`, turn off **Light** before exporting in the viewer. Compare decoded RGBA pixels at the same squash, spacing and outline. The viewer enables lighting by default.

## In a game engine

Use the [sprite-stacking integration guide](sprite-stacking-guide.md) for live drawing code, static and animated direction-sheet layouts, heading conventions and pixel-perfect viewport settings. Its verification checklist covers layer order, sorting, scale and rotation.

## Voxel models in and out

- **Out:** `--vox` writes MagicaVoxel's format: SIZE (W, D, H), XYZI with x right, y away from the viewer (our y flipped) and z up, and a 256-entry RGBA palette.
- **In:** if the user already has a voxel model, export its layers from the voxel editor as a slice sheet. Alternatively, parse the `.vox` chunks into `vol[z, y, x]`, flipping y so the front faces +y. Then render with `stack.py` as usual.
