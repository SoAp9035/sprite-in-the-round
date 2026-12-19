<div align="center">

# sprite-in-the-round

**Turn pixel-art sprites into 3D models with your AI agent.**

<img src="docs/examples/turntables.webp" width="900" alt="Four pixel-art views of a monster truck, a mushroom cottage and an arcade cabinet beside their rotating 3D models.">

GPT-6.2 Sol used this skill at low reasoning effort to build each model from the four drawings on the left.<br />
<sub>Blender rendered the turntables from the exported GLB files.</sub>

![Agent Skill](https://img.shields.io/badge/Agent_Skill-SKILL.md-6e56cf?style=flat-square)
![Python](https://img.shields.io/badge/Python-3.9%2B-3776ab?style=flat-square&logo=python&logoColor=white)
![Exports](https://img.shields.io/badge/exports-GLB_·_OBJ_·_VOX_·_slices-2f855a?style=flat-square)
[![License: MIT](https://img.shields.io/badge/license-MIT-555?style=flat-square)](LICENSE)

[Example files](#example-files) · [Quick start](#quick-start) · [What's inside](#whats-inside) · [Usage examples](#usage-examples) · [Compatibility](#compatibility) · [Contributing](#contributing)

</div>

---

## Example files

| GLB model | Details to look for | Pixel art | Editable layers |
|---|---|---|---|
| [Monster truck](docs/examples/monster-truck.glb) | Separate tyres, exposed axles and a recessed bed | [Four views](docs/examples/monster-truck_views.png) | [40 slices](docs/examples/monster-truck_slices.png) |
| [Mushroom cottage](docs/examples/mushroom-cottage.glb) | Spots wrapping around the cap and an open chimney | [Four views](docs/examples/mushroom-cottage_views.png) | [40 slices](docs/examples/mushroom-cottage_slices.png) |
| [Arcade cabinet](docs/examples/arcade-cabinet.glb) | Recessed screen, raised joystick and buttons | [Four views](docs/examples/arcade-cabinet_views.png) | [49 slices](docs/examples/arcade-cabinet_slices.png) |

[Watch the truck drift](#a-monster-truck-for-an-arcade-racer) and download the 16-direction sprite sheets for a 2D racer.

## How it works

The [skill](SKILL.md) guides your agent through building a model one horizontal layer at a time. Each layer is a slice of pixel art. You can edit the slices in a single PNG called a slice sheet.

For a static 3D model, the agent exports a solid mesh in GLB and OBJ formats. By default, you also get the slice sheet, a PNG preview and an offline HTML viewer.

For a 2D game, you can rotate and draw the slices as a sprite stack at runtime. You can also ask the agent to render a sprite sheet with one image per direction.

| What you provide | How the agent builds the model |
|---|---|
| Object views | The agent combines top, side, front and back views at the same scale. Two or three views may be enough. |
| Character sheet | The agent uses the same pose drawn from several directions to sculpt each body part. |
| Single sprite | The agent estimates the depth and fills in details on the hidden sides. |
| Description | The agent draws the missing views or builds the model out of basic shapes. |

## Quick start

### Install the skill

Open your project and paste this prompt into your agent.

```text
Set up the sprite-in-the-round skill locally for this project. We use uv. https://github.com/SoAp9035/sprite-in-the-round
```

To install it yourself, run these commands in your project directory. The sparse checkout skips the examples and tests.

```bash
SKILL="$PWD/.agents/skills/sprite-in-the-round"
git clone --depth 1 --filter=blob:none --sparse https://github.com/SoAp9035/sprite-in-the-round.git "$SKILL"
git -C "$SKILL" sparse-checkout set assets references scripts
```

To install the skill for all projects, set `SKILL="$HOME/.agents/skills/sprite-in-the-round"` before you clone the repository. For Claude Code, you can replace `.agents` with `.claude` in either path. Keep the folder name `sprite-in-the-round`. If your agent looks elsewhere for skills, point it at [SKILL.md](SKILL.md).

To include the examples, install the full repository with the Skills command-line tool. This requires Node.js 22.20 or later.

```bash
npx skills add SoAp9035/sprite-in-the-round
```

Add `-g` to install for all projects. To use the same tool without the examples, make the sparse checkout outside your project. Then run `npx skills add "$SKILL"` in your project directory.

### Set up Python

Use [uv](https://docs.astral.sh/uv/) to manage Python and the script dependencies. `uv run` reads each script's requirements and installs its dependencies in an isolated environment.

Run these checks to verify that both scripts print their help text.

```bash
uv run "$SKILL/scripts/pixel_grid.py" --help
uv run "$SKILL/scripts/stack.py" --help
```

Both scripts require Python 3.9 or later, NumPy and Pillow. Grid recovery also requires SciPy and headless OpenCV.

### Ask your agent

Attach your art and describe the output you need. For example, "Turn this pixel art into a 3D model I can open in Blender." An agent that can inspect images can identify which way each view faces and match poses across a character sheet.

## What's inside

### Reference guides

The agent reads these guides as needed.

| Guide | What it explains |
|---|---|
| [clean-input.md](references/clean-input.md) | How to recover the original pixel grid from a screenshot, enlarged image or JPEG |
| [making-views.md](references/making-views.md) | How to draw missing views with grids of text characters |
| [build-volume.md](references/build-volume.md) | How to position and paint shapes in a voxel grid, with worked examples |
| [sculpt-a-character.md](references/sculpt-a-character.md) | How to sculpt and paint each body part in flat colours |
| [sheets-and-animation.md](references/sheets-and-animation.md) | How to read character sheets and animate slice sheets |
| [render-and-ship.md](references/render-and-ship.md) | How `stack.py` renders slices, exports files and handles voxel imports |
| [sprite-stacking-guide.md](references/sprite-stacking-guide.md) | How to draw pixel-perfect sprite stacks in a game engine. This guide adapts material from SpriteCook. |

### Tools

| Path | What it does |
|---|---|
| [`scripts/pixel_grid.py`](scripts/pixel_grid.py) | Recovers the original pixel grid and splits model sheets into views. |
| [`scripts/voxlib.py`](scripts/voxlib.py) | Provides functions for building and painting models, including `stack_views`, `carve`, `sculpt`, `decal`, `lathe`, `inflate` and `paint`. |
| [`scripts/stack.py`](scripts/stack.py) | Exports a slice sheet as a static mesh, a preview and an offline viewer. It can also render 2D sprites and animations. |
| [`scripts/glb.py`](scripts/glb.py) | Writes GLB and OBJ files for `stack.py`. |
| [`assets/viewer.html`](assets/viewer.html) | Displays the model with lighting and ambient occlusion. You can inspect individual slices, separate the layers or export 16 directions. |

<details>
<summary><b>Repository layout</b></summary>

```
SKILL.md                instructions for the agent
references/             guides loaded on demand
scripts/                pixel_grid.py, voxlib.py, stack.py, glb.py, vendored pixelfixer/
assets/viewer.html      standalone slice-sheet viewer
evals/evals.json        test prompts in the agentskills.io evaluation format
evals/files/            sample input art for the evals
evals/test_*.py         regression tests
evals/check_viewer.py   optional Chrome tests for the offline viewer
```

</details>

## Usage examples

### A monster truck for an arcade racer

<p align="center">
  <img src="docs/examples/monster-truck-drift.webp" width="900" alt="A blue monster truck with a flame-painted hood countersteers around a traffic cone, trailing two plumes of tyre smoke.">
</p>

We separated the wheels from the [40 layers](docs/examples/monster-truck_slices.png) so the front wheels could steer into the slide. We animated the truck in Blender at 50 frames per second and exported this preview at 25 fps. The [downloadable GLB](docs/examples/monster-truck.glb) is static.

To get 16 directions for a 2D racer, attach the [truck drawings](docs/examples/monster-truck_views.png) and try this prompt.

> Can you turn these four views into a 3D monster truck for my game? Keep the flames and chunky tyres, with daylight under the truck and between the wheels. I'd like a GLB and 16 directions for my arcade racer. Angle the camera so I can see both the hood and the wheels.

| Download | Cell size | Camera settings |
|---|---|---|
| [Angled view](docs/examples/monster-truck-angled_dirs16.png) | 85 × 79 px | `--squash 0.5 --spacing 0.87` |
| [Straight down](docs/examples/monster-truck_dirs16.png) | 85 × 85 px | `--squash 1 --spacing 0` |

Both transparent sheets have two rows of eight sprites. Read left to right, starting with the truck facing right. Each step turns it 22.5° clockwise.

To export the angled sheet and try the interactive viewer, run this from the full repository root. In a sparse checkout, fetch the examples first with `git sparse-checkout add docs/examples`.

```bash
uv run scripts/stack.py docs/examples/monster-truck_slices.png -o out/truck --dirs 16 --squash 0.5 --spacing 0.87
```

Open `out/truck/monster-truck_viewer.html`. Drag to rotate the truck or switch to **Exploded** to see how the layers fit together.

### Prompts

These examples come from the skill's [test prompts](evals/evals.json).

| Prompt | Result |
|---|---|
| "I took a screenshot of my 64 × 64 potion sprite. Can you make a 3D model I can rotate?" | The agent recovers the original pixel grid and exports the model, slice sheet, preview and viewer. |
| "Here are the top and side views of my car. I need 16 directions for my top-down racer in Godot." | The agent restores the original resolution and carves the model using both views. You get the slices and a 16-direction sheet. |
| "Make this mushroom guy 3D." | The agent estimates the depth and draws the back. You get the model, slice sheet, preview and viewer. |
| "Make a wooden treasure chest about 24 pixels wide for my top-down game. I use sprite stacking and have no art." | The agent draws a slice sheet from scratch. |
| "I need a street lamp about 40 pixels tall for my sprite-stacking game. I also need an OBJ for Blender." | You get a slice sheet for the game and the model in GLB and OBJ formats. |

### Run the scripts yourself

<p align="center">
  <img src="docs/pipeline.webp" width="855" alt="The animation shows how to recover the car's pixel grid, cut the model into horizontal slices and stack the slices.">
</p>

Run these commands beside your input files. Set `SKILL` to the absolute path of the folder containing `SKILL.md`.

#### Recover the original pixel grid

Choose the command that matches your input. Replace the example dimensions with your art's original dimensions.

```bash
uv run "$SKILL/scripts/pixel_grid.py" sheet.png -o art.png --split
uv run "$SKILL/scripts/pixel_grid.py" screenshot.png -o art.png --size 64x64
uv run "$SKILL/scripts/pixel_grid.py" walk.png -o pose.png --split --cell-size 24x24
```

Use `--size` for the full canvas. For an animation sheet, `--cell-size` is the size of one native frame, including padding. It preserves motion and empty frames. Add `--pixel 1` if the input is already at native resolution.

#### Build the model

For the car example, save the four views as `top.png`, `side.png`, `front.png` and `back.png`. Save this script as `build.py`.

```python
# /// script
# dependencies = ["numpy", "pillow"]
# ///
import sys
sys.path.insert(0, sys.argv[1])
from voxlib import load, save_sheet, stack_views, trim

volume, outline = stack_views(top=load("top.png"), side=load("side.png"),
                              front=load("front.png"), back=load("back.png"))
save_sheet(trim(volume), "car_slices.png", outline=outline)
```

#### Export the model

Run `build.py` to create the slice sheet. Then use `stack.py` to export the mesh, preview and viewer.

```bash
uv run build.py "$SKILL/scripts"
uv run "$SKILL/scripts/stack.py" car_slices.png
```

Add `--all` for a 16-direction sheet, a turntable GIF and a MagicaVoxel file. For a 16-direction sheet with the camera pointing straight down, use the second command.

```bash
uv run "$SKILL/scripts/stack.py" car_slices.png --all
uv run "$SKILL/scripts/stack.py" car_slices.png --dirs 16 --squash 1 --spacing 0
```

#### Animate a sprite stack

Pass equal-sized poses to `save_sheet([idle, jump, idle], "bounce_slices.png")`. Keep a common origin and trim the whole list together. The following command renders a fixed front view and 16 game directions.

```bash
uv run "$SKILL/scripts/stack.py" bounce_slices.png --gif-angle 0 --fps 8 --dirs 16
```

The direction PNG has 16 rows and three columns. The viewer lets you scrub poses with **Frame**. Use **Fit** to restore automatic zoom, and switch **Light** off to compare with the Python exports. For GLB or OBJ, save and export a single pose separately.

<details>
<summary><b>Output files</b></summary>

| File | Contents |
|---|---|
| `NAME.glb` | The solid mesh has flat colours and an embedded palette texture. The Y axis points up and the front faces positive Z. The default scale is 16 art pixels per metre. Use `--height M` or `--ppm N` to change it. |
| `NAME.obj` | This file contains the same mesh. Keep it with `NAME.mtl` and `NAME_palette.png`. |
| `NAME_preview.png` | The preview shows eight angles of the stack followed by flat front, side, back and top views. |
| `NAME_dirsN.png` | Use `--dirs N` to render N directions for a 2D game. |
| `NAME_turntable.gif` | Use `--gif` to rotate the model as it cycles through the poses. |
| `NAME_animation.gif` | Use `--gif-angle DEG` to play one cycle at a fixed angle at up to 50 frames per second. |
| `NAME_viewer.html` | Drag to rotate the model offline. Use `--no-viewer` to skip this file. |
| `NAME.vox` | Use `--vox` to export a MagicaVoxel model. |

See [render-and-ship.md](references/render-and-ship.md) for every option.

</details>

## Compatibility

| Environment | Requirements and formats |
|---|---|
| Agents | Use Claude Code, a client that reads `.agents/skills/` or an agent that can follow `SKILL.md`. |
| Python | See [Set up Python](#set-up-python) for versions and dependencies. |
| 3D tools | Use GLB for Blender, Godot, three.js and web viewers. Unity can load GLB with glTFast. Use OBJ for other mesh editors and `.vox` for MagicaVoxel. |
| 2D games | Use slice sheets for live sprite stacking or render the directions in advance. See the [integration guide](references/sprite-stacking-guide.md). |

## Contributing

1. Run the regression tests before you open a pull request.

   ```bash
   uv run --with numpy --with pillow --with scipy --with opencv-python-headless python -m unittest discover -s evals
   ```

2. When changing the viewer, run the offline browser checks with Chrome installed. They use Playwright in a separate environment.

   ```bash
   uv run evals/check_viewer.py -v
   ```

3. If you change the agent's behaviour, update or add a case in [`evals/evals.json`](evals/evals.json) in the agentskills.io evaluation format.
4. Keep `SKILL.md` focused on the core workflow and move detail into `references/`.

## License

Copyright © 2026 Ahmet Burhan Kayalı. The [MIT License](LICENSE) covers this project.

The damaged-grid detector in [`scripts/pixelfixer/`](scripts/pixelfixer/) comes from [Pixel Art Fixer](https://github.com/Retro-Diffusion/pixel-art-fixer/tree/ef376e57e1c272633ca2dbf5f29ec3fcf6596465/python/pixelfixer) under the [MIT License](scripts/pixelfixer/LICENSE).
