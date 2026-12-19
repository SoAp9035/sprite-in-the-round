<div align="center">

# sprite-in-the-round

**Turn pixel-art sprites into 3D models with your AI agent.**

<img src="docs/examples/turntables.gif" width="900" alt="Four pixel-art views of a monster truck, a mushroom cottage and an arcade cabinet beside their rotating 3D models.">

**GPT-6.2 Sol (low effort)** used this skill to build each model from the four drawings on its left.<br />
<sub>The turntables show the exported GLBs in Blender.</sub>

![Agent Skill](https://img.shields.io/badge/Agent_Skill-SKILL.md-6e56cf?style=flat-square)
![Python](https://img.shields.io/badge/Python-3.9%2B-3776ab?style=flat-square&logo=python&logoColor=white)
![Exports](https://img.shields.io/badge/exports-GLB_·_OBJ_·_VOX_·_slices-2f855a?style=flat-square)
[![License: MIT](https://img.shields.io/badge/license-MIT-555?style=flat-square)](LICENSE)

[Example files](#example-files) · [Quick Start](#quick-start) · [What's Inside](#whats-inside) · [Usage Examples](#usage-examples) · [Compatibility](#compatibility) · [Contributing](#contributing)

</div>

---

## Example files

| Model (GLB) | Details to look for | Pixel art | Editable layers |
|---|---|---|---|
| [**Monster truck**](docs/examples/monster-truck.glb) | Separate tyres, exposed axles and a recessed bed | [Four views](docs/examples/monster-truck_views.png) | [40 slices](docs/examples/monster-truck_slices.png) |
| [**Mushroom cottage**](docs/examples/mushroom-cottage.glb) | Spots wrapping around the cap and an open chimney | [Four views](docs/examples/mushroom-cottage_views.png) | [40 slices](docs/examples/mushroom-cottage_slices.png) |
| [**Arcade cabinet**](docs/examples/arcade-cabinet.glb) | Recessed screen, raised joystick and buttons | [Four views](docs/examples/arcade-cabinet_views.png) | [49 slices](docs/examples/arcade-cabinet_slices.png) |

[Watch the truck drift](#a-monster-truck-for-an-arcade-racer) and download the 16-direction sprite sheets for a 2D racer.

## Introduction

`sprite-in-the-round` is an [Agent Skill](SKILL.md) that teaches an AI agent how to turn 2D pixel art into a static 3D model. Give it a sprite, an object turnaround or a directional character sheet. By default you get a **GLB**, an **OBJ**, a slice sheet, a PNG preview and an offline HTML viewer.

The agent builds the shape as **horizontal pixel layers**. The same layers work two ways:

- as a **solid mesh** you can open in Blender or import into a game engine, and
- as a **sprite stack** for fake-3D turning in a 2D game.

**What works best as input**

| Input | How the agent uses it |
|---|---|
| **Object model sheet** | Top, side, front and back at the same scale give the most information. Two or three views can be enough. |
| **Character sheet** | Matching poses from several directions, sculpted part by part. |
| **A single sprite** | Works too. Depth, top and back details are inferred. |
| **Only a description** | The agent draws the views itself or builds from primitives. |

## Quick Start

**1. Install the skill.** For a small project install, use a sparse checkout. This keeps the demo media and tests out of your project.

```bash
SKILL="$PWD/.agents/skills/sprite-in-the-round"
git clone --depth 1 --filter=blob:none --sparse https://github.com/SoAp9035/sprite-in-the-round.git "$SKILL"
git -C "$SKILL" sparse-checkout set assets references scripts
```

For all projects, set `SKILL="$HOME/.agents/skills/sprite-in-the-round"` instead. For Claude Code you can use `.claude/skills/`. Keep the folder name `sprite-in-the-round`.

For the full repository including the examples, use the Skills CLI with Node.js 22.20+.

```bash
npx skills add SoAp9035/sprite-in-the-round
```

Add `-g` to install for your user. To use the CLI with a lightweight copy, make the sparse checkout above in a separate folder and run `npx skills add "$SKILL"` from your project.

| Agent | Location |
|---|---|
| Claude Code | `~/.claude/skills/sprite-in-the-round` or `<project>/.claude/skills/` |
| Clients following the cross-client convention | `~/.agents/skills/sprite-in-the-round` or `<project>/.agents/skills/` |
| Other agents | Check where they load skills from, or point them at `SKILL.md`. |

**2. Have the dependencies available.** The helper scripts need Python 3.9+ with NumPy and Pillow. Grid recovery also uses SciPy and headless OpenCV. With [uv](https://docs.astral.sh/uv/) installed, `uv run "$SKILL/scripts/<name>.py"` installs them automatically from the script headers.

**3. Ask your agent.** Attach your art and describe what you need. The skill triggers on requests like *"make this pixel art 3D"*, pixel art to GLB/OBJ, voxel props, sprite stacking, or rotatable pixel art.

> [!TIP]
> The skill works best with an agent that can look at images: it reads views, faces and poses from the art itself.

## What's Inside

### The skill

| | Skill | Description |
|---|---|---|
| 🧊 | [**sprite-in-the-round**](SKILL.md) | Build a static, rotatable 3D pixel-art model from a sprite, a 4-view model sheet, a turnaround, a directional character sheet, or just a description. Export it as GLB and OBJ for any 3D tool or engine, or as sprite-stack slices and direction sheets for a 2D game. |

### Reference guides

The agent loads these on demand while it works.

| Stage | Guide | Covers |
|---|---|---|
| Input | [clean-input.md](references/clean-input.md) | Getting clean, native-resolution pixel art from screenshots, upscales and JPEGs |
| Input | [making-views.md](references/making-views.md) | Designing views you don't have, as character grids |
| Build | [build-volume.md](references/build-volume.md) | Volume coordinates, painting, primitives and worked examples |
| Build | [sculpt-a-character.md](references/sculpt-a-character.md) | Sculpting characters part by part with clean, flat paint |
| Build | [sheets-and-animation.md](references/sheets-and-animation.md) | Reading character sheets and animating slice sheets |
| Ship | [render-and-ship.md](references/render-and-ship.md) | `stack.py` outputs, exact render math and voxel import/export |
| Ship | [sprite-stacking-guide.md](references/sprite-stacking-guide.md) | Sprite stacking, game-engine integration and pixel-perfect rendering (adapted from SpriteCook) |

### Tools

| Path | Purpose |
|---|---|
| [`scripts/pixel_grid.py`](scripts/pixel_grid.py) | Screenshot / upscale / JPEG → native pixel art; splits model sheets into views |
| [`scripts/voxlib.py`](scripts/voxlib.py) | Building blocks the agent imports: `stack_views`, `carve`, `sculpt`, `decal`, `lathe`, `inflate`, `paint`, … |
| [`scripts/stack.py`](scripts/stack.py) | Static GLB + OBJ and preview from a slice sheet, plus optional 2D exports |
| [`scripts/glb.py`](scripts/glb.py) | GLB and OBJ mesh writers used by `stack.py` |
| [`assets/viewer.html`](assets/viewer.html) | Standalone viewer: 3D normal/AO lighting, slice scan, exploded view, 16-direction export |

<details>
<summary><b>Repository layout</b></summary>

```
SKILL.md                technique, workflow, gotchas (loaded when the skill triggers)
references/             guides loaded on demand
scripts/                pixel_grid.py, voxlib.py, stack.py, glb.py, vendored pixelfixer/
assets/viewer.html      standalone slice-sheet viewer
evals/evals.json        test prompts (agentskills.io eval format)
evals/files/            sample input art for the evals
evals/test_*.py         regression tests
evals/check_viewer.py   optional Chrome tests for the offline viewer
```

</details>

## Usage Examples

### A monster truck for an arcade racer

<p align="center">
  <img src="docs/examples/monster-truck-drift.webp" width="900" alt="A blue monster truck with a flame-painted hood countersteers around a traffic cone, trailing two plumes of tyre smoke.">
</p>

Watch the front wheels steer into the slide. For this **50 fps** demo, we separated the wheels from the [40 voxel layers](docs/examples/monster-truck_slices.png) and animated the truck in Blender. The [downloadable GLB](docs/examples/monster-truck.glb) is static.

For a 2D racer, the skill can render the same layers from 16 directions. Attach the [truck drawings](docs/examples/monster-truck_views.png) and try this prompt.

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

Adapted from the skill's [evals](evals/evals.json):

| You say | You get |
|---|---|
| *"I took a screenshot of my potion sprite in my pixel editor. It's 64x64. Can you turn it into a 3D thing I can spin around?"* | Grid recovered from the screenshot, then a GLB, OBJ, slice sheet, preview and viewer |
| *"Here are the top and side views of my little car. I need 16 direction sprites for my top-down racer in Godot."* | Art brought to native size, a carved volume, the slice sheet and a 16-direction sheet |
| *"Make this mushroom guy 3D."* | A model with inferred depth and back, plus GLB, OBJ, slice sheet, preview and viewer |
| *"Can you make me a sprite-stacked wooden treasure chest, about 24 px wide, for my top-down game? I don't have any art."* | A slice sheet designed from scratch |
| *"I need a street lamp for my top-down sprite-stacking game, about 40 px tall, and the same lamp as an .obj for Blender."* | A slice sheet for the game plus GLB and OBJ |

### Under the hood

<p align="center">
  <img src="docs/pipeline.gif" width="855" alt="The car from evals/files goes through grid recovery, horizontal slicing and sprite stacking.">
</p>

Run these commands beside your input files. Set `SKILL` to the absolute path of the folder containing `SKILL.md`.

**Recover native pixels** from an enlarged, blurry or screenshotted image:

```bash
uv run "$SKILL/scripts/pixel_grid.py" sheet.png -o art.png --split
uv run "$SKILL/scripts/pixel_grid.py" screenshot.png -o art.png --size 64x64
uv run "$SKILL/scripts/pixel_grid.py" walk.png -o pose.png --split --cell-size 24x24
```

Use `--size` for the full canvas. For an animation sheet, `--cell-size` is the size of one native frame, including padding. It preserves motion and empty frames. Add `--pixel 1` if the input is already at native resolution.

**Build the volume** with a small script that imports `voxlib`.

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

**Export and inspect**

```bash
uv run build.py "$SKILL/scripts"
uv run "$SKILL/scripts/stack.py" car_slices.png          # car.glb, car.obj (+ .mtl, palette), car_preview.png, car_viewer.html
uv run "$SKILL/scripts/stack.py" car_slices.png --all    # + 16-direction sheet, turntable GIF, .vox
uv run "$SKILL/scripts/stack.py" car_slices.png --dirs 16 --squash 1 --spacing 0  # straight down
```

**Animate a sprite stack**

Pass equal-sized poses to `save_sheet([idle, jump, idle], "bounce_slices.png")`. Keep a common origin and trim the whole list together. The following command renders a fixed front view and 16 game directions.

```bash
uv run "$SKILL/scripts/stack.py" bounce_slices.png --gif-angle 0 --fps 8 --dirs 16
```

The direction PNG has 16 rows and three columns. The viewer lets you scrub poses with **Frame**. Use **Fit** to restore automatic zoom, and switch **Light** off to compare with the Python exports. For GLB or OBJ, save and export a single pose separately.

<details>
<summary><b>Output files</b></summary>

| File | Contents |
|---|---|
| `NAME.glb` | Solid, flat-coloured mesh with an embedded palette texture. Y up, front +Z, 16 art pixels per metre (`--height M` or `--ppm N` to rescale). |
| `NAME.obj` | The same mesh as OBJ, with `NAME.mtl` and `NAME_palette.png` (keep the three together). |
| `NAME_preview.png` | Eight turns of the stack, then flat front, side, back and top views. |
| `NAME_dirsN.png` | `--dirs N`: N facings for a 2D game. |
| `NAME_turntable.gif` | `--gif` rotates through the poses. |
| `NAME_animation.gif` | `--gif-angle DEG` plays one cycle at a fixed angle with up to 50 fps. |
| `NAME_viewer.html` | Self-contained, drag-to-turn viewer (`--no-viewer` skips it). |
| `NAME.vox` | `--vox`: MagicaVoxel model. |

See [render-and-ship.md](references/render-and-ship.md) for every option.

</details>

## Compatibility

| | |
|---|---|
| **Agents** | Claude Code, clients that load skills from `.agents/skills/`, or any agent you can point at `SKILL.md`. Best with an agent that can look at images. |
| **Runtime** | Python 3.9+ with NumPy and Pillow; SciPy and headless OpenCV for grid recovery. [uv](https://docs.astral.sh/uv/) recommended. |
| **3D tools** | GLB for Blender, Godot, Unity (via glTFast), three.js and web viewers; OBJ for everything else; `.vox` for MagicaVoxel. |
| **2D games** | Slice sheets for live sprite stacking, or pre-rendered direction sheets. See the [integration guide](references/sprite-stacking-guide.md). |

## Contributing

Contributions are welcome. Before opening a pull request:

1. Run the regression tests:

   ```bash
   uv run --with numpy --with pillow --with scipy --with opencv-python-headless python -m unittest discover -s evals
   ```

2. When changing the viewer, run the offline browser checks with Chrome installed. They use Playwright in a separate environment.

   ```bash
   uv run evals/check_viewer.py -v
   ```

3. If you change the agent's behaviour, update or add a case in [`evals/evals.json`](evals/evals.json) (agentskills.io eval format).
4. Keep `SKILL.md` focused on the core workflow and move detail into `references/`.

## License

Released under the [MIT License](LICENSE) © 2026 Ahmet Burhan Kayalı.

The damaged-grid detector in [`scripts/pixelfixer/`](scripts/pixelfixer/) is vendored from [Pixel Art Fixer](https://github.com/Retro-Diffusion/pixel-art-fixer/tree/ef376e57e1c272633ca2dbf5f29ec3fcf6596465/python/pixelfixer) under the [MIT License](scripts/pixelfixer/LICENSE).
