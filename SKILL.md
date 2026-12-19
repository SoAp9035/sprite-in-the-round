---
name: sprite-in-the-round
description: Turn pixel art into a rotatable voxel model, sprite stack, or game-ready direction sheet. Use for pixel art to GLB or OBJ, sprite stacking, voxel props and characters, and pixel-art turntables. Accepts one sprite, screenshots, model sheets, directional poses, or a description. Meshes are static. Animated exports use 2D frames.
metadata:
  technique-source: "references/sprite-stacking-guide.md"
  version: "2.8"
---

# Sprite in the round

Build a coloured voxel volume from the art. Each horizontal layer is a slice. The same slices can become a solid mesh, a live sprite stack, or pre-rendered sprites.

## Choose the output first

| Request | Deliver | Check |
|---|---|---|
| Static 3D model | By default, GLB, OBJ with its MTL and palette PNG, slice sheet, preview and offline HTML viewer | Upright mesh, intended scale, open holes and correct reverse view |
| Live sprite stacking | Slice sheet, slice count, slice dimensions, camera settings and viewer | Pivot stays put as the object turns |
| Direction sprites | Transparent `--dirs N` PNG and cell layout from the JSON, plus editable slices | Facing 0 points right, increasing clockwise. Preview 0° faces down. |
| Animation | One sheet of equal-sized poses, viewer and requested GIF or `--dirs N` outputs | Ground line, motion and frame order. Export a single pose separately if the user also needs a mesh. |

Respect narrower format requests. Explain which views supplied the shape and what you inferred. See [engine integration](references/sprite-stacking-guide.md) for live drawing, Godot heading code and pixel-perfect scaling.

## Prepare the art

Work beside the project inputs. Set `SKILL` to the absolute folder containing this file. The examples use `uv run` to install script dependencies. With Python 3.9+ alone, install NumPy and Pillow, plus SciPy and headless OpenCV for grid recovery.

Keep clean native PNGs at one art pixel per voxel. Check each view separately for enlargement. For damaged or enlarged art, use [grid recovery](references/clean-input.md). Choose the matching command and substitute the actual dimensions.

```bash
uv run "$SKILL/scripts/pixel_grid.py" screenshot.png -o art.png --size 64x64
uv run "$SKILL/scripts/pixel_grid.py" sheet.png -o views.png --split
uv run "$SKILL/scripts/pixel_grid.py" walk.png -o pose.png --split --cell-size 24x24
```

`--size` specifies the entire native canvas. `--cell-size` specifies one native frame, including padding. Use `--pixel 1` for an already native sheet. Inspect the enlarged check PNG for eyes, outlines, transparency and highlights. Compare `grid_candidates` when ambiguous. Confirm `view_guess` by features. For [directional sheets and animation](references/sheets-and-animation.md), check registration against the original before modelling.

## Build the shape

Use [voxlib and the worked examples](references/build-volume.md). The RGBA array is indexed as `vol[z, y, x]`. Ground is z = 0. The front points down the slice (+y). The first slice is on the left.

| Available art | Starting point |
|---|---|
| Object with top and side views | `stack_views` strips silhouette outlines, shares colours, carves and shades. Add front and back when available. Match top length to side length, and end heights to side height. Default noses point down in the top view and left in profile. |
| Character with multiple directions | Match the same pose using face, feet and gear. [Sculpt by parts](references/sculpt-a-character.md) with `part_rows` and `sculpt`. Paint flat colours and use `decal` on the correct side. Projecting every view onto curved walls can produce specks at 45°. |
| Single sprite | Infer depth and hidden surfaces. Use `lathe(front, wrap=60)` for round objects, `inflate` for organic forms, `extrude` for thin emblems or `heightmap` for top-down art. Repaint the back and top so eyes, labels and highlights stay where intended. |
| Description or missing profiles | Use primitives or [draw the missing views](references/making-views.md). Pick a scale and palette suited to the requested asset. |

For example, save this as `build.py` beside two native car views.

```python
# /// script
# dependencies = ["numpy", "pillow>=9.1"]
# ///
import sys
sys.path.insert(0, sys.argv[1])
from voxlib import load, save_sheet, stack_views, trim

vol, outline = stack_views(top=load("top.png"), side=load("side.png"))
save_sheet(trim(vol), "car_slices.png", outline=outline)
```

```bash
uv run build.py "$SKILL/scripts"
uv run "$SKILL/scripts/stack.py" car_slices.png --dirs 16
```

With only two views, inspect the bottom slice for wheels joined across the axle and check the cabin width. Cut enclosed gaps and add protrusions as separate parts. Preserve intentional interior lines. Pass the removed outline colour to `save_sheet` so the 2D renderer restores it once. Keep intentional pivot padding when trimming. Trim animation frames together.

## Export and verify

- **Camera.** The default shows the top and sides. For a straight-down racer add `--squash 1 --spacing 0`. For a standing character try `--squash 0.4 --no-shadow`. Judge mesh proportions from the flat views or an importer. The default turned preview exaggerates height.
- **Animation.** Use `--gif-angle 0 --fps 8` for a front-facing loop or `--gif` for a turntable. Animated direction sheets have one row per facing and one column per pose.
- **Mesh.** Y is up, +Z is forward, and scale defaults to 16 art pixels per metre. Use `--height 1.6` for a 1.6 m character or one `--ppm` across a set. Check the mesh in an importer when available.
- **Read the JSON.** Check `files`, `warnings` and any `missed_slices`. Low squash can hide even a 2×2 post. Try increasing squash or thickening the part in a 2D copy. Preserve thin details in the mesh.
- **Inspect the result.** Compare flat views with the source, check 45° and 135° for streaks, inspect exploded layers for gaps and review the light and dark swatches at 1:1. Check requested game facings and scrub animated frames. Fix the volume and export again when needed.

See [rendering and delivery](references/render-and-ship.md) for layouts, viewer controls, shader strips, scale and VOX export.
