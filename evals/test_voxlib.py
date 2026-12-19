"""Regression cases for carving and stack warnings, each built from a real mistake.
Run with: uv run --with numpy --with pillow python -m unittest discover -s evals"""
import json
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest

import numpy as np
from PIL import Image

SCRIPTS = Path(__file__).resolve().parents[1] / "scripts"
sys.path.insert(0, str(SCRIPTS))
from voxlib import (bevel, blank, carve, crop, decal, facing, lathe, load_sheet, part_rows, paint, rrect,  # noqa: E402
                    save_sheet, sculpt, shade, shared_palette, stack_views, strip_outline, trim)
from stack import compute_normals, detect_emissive, elevations, render, thin_runs  # noqa: E402

RED, DRK, TYR, BARK, LEAF = (210, 40, 50), (40, 50, 70), (30, 30, 34), (110, 70, 40), (60, 150, 70)


def view(w, h, rects):
    a = np.zeros((h, w, 4), np.uint8)
    for x0, y0, x1, y1, c in rects:
        a[y0:y1, x0:x1] = (*c, 255)
    return a


def outlined(v):
    """A 1-px dark outline on every empty pixel 4-adjacent to the drawing, as artists draw it."""
    h, w = v.shape[:2]
    o = np.zeros((h + 2, w + 2, 4), np.uint8)
    o[1:-1, 1:-1] = v
    m = o[..., 3] > 0
    p = np.pad(m, 1)
    o[~m & (p[:-2, 1:-1] | p[2:, 1:-1] | p[1:-1, :-2] | p[1:-1, 2:])] = (15, 15, 20, 255)
    return o


def dark(a):
    return int(((a[..., :3].astype(int).sum(-1) < 60) & (a[..., 3] > 0)).sum())


class CarveTests(unittest.TestCase):
    def test_lathe_missing_top_pixel_uses_exposed_layer_colour(self):
        front = view(5, 2, [(0, 0, 5, 1, RED), (0, 1, 5, 2, LEAF)])
        top = view(5, 5, [(0, 0, 5, 5, BARK)])
        top[2, 2] = 0
        vol = lathe(front, top=top)
        self.assertEqual(tuple(vol[1, 2, 2]), (*RED, 255))
        self.assertEqual(tuple(vol[1, 2, 1]), (*BARK, 255))

    def test_asymmetric_views_keep_their_orientation(self):
        top = view(6, 8, [(0, 0, 6, 8, LEAF), (1, 2, 2, 3, RED)])
        right = view(8, 5, [(0, 0, 8, 5, RED), (1, 2, 2, 3, LEAF)])
        left = view(8, 5, [(0, 0, 8, 5, BARK), (2, 2, 3, 3, TYR)])
        front = view(6, 5, [(0, 0, 6, 5, DRK)])
        for nose, side, side2 in (("left", right, left), ("right", left, right)):
            for roof in (top, None):
                vol = carve(top=roof, side=side, side2=side2, side_nose=nose, front=front)
                np.testing.assert_array_equal(elevations(vol)[1][2], right[2])
                np.testing.assert_array_equal(vol[2, :, 0], left[2])
                if roof is None:
                    np.testing.assert_array_equal(vol[-1, 4, [0, -1]], [left[0, 4], right[0, 3]])
        vol = carve(top=np.rot90(top, 2), top_nose="up", side=right)
        np.testing.assert_array_equal(elevations(vol)[3], top)

    def test_side_decals_match_the_drawings(self):
        vol = blank(5, 8, 6)
        vol[:] = (*DRK, 255)
        mask = vol[..., 3] > 0
        for side, x, nose in (("right", -1, 1), ("left", 0, 6)):
            drawing = view(8, 5, [(nose, 2, nose + 1, 3, RED)])
            decal(vol, drawing[:, ::-1], mask, side)
            np.testing.assert_array_equal(vol[2, 6, x], (*RED, 255))
            np.testing.assert_array_equal(vol[2, 1, x], (*DRK, 255))

    def test_outline_in_concave_corners_is_stripped(self):
        # A cap on a stem over a base plate: outline pixels in the corners under the cap touch
        # the outside only diagonally. They used to survive as dark voxels inside the stack.
        side = outlined(view(24, 24, [(0, 0, 24, 10, RED), (9, 10, 15, 20, BARK), (0, 20, 24, 24, LEAF)]))
        stripped, rgb = strip_outline(side)
        self.assertEqual(dark(stripped), 0)
        self.assertEqual(rgb, (15, 15, 20))
        top = outlined(view(24, 24, [(0, 0, 24, 24, RED)]))
        vol = carve(*(strip_outline(v)[0] for v in (top, side, side, side)))
        self.assertEqual(dark(vol), 0)

    def test_rounded_keeps_a_round_base_and_rounds_the_tower(self):
        # A thin tower on a wide disc. Rounding after the top view cut the disc eroded it.
        yy, xx = np.mgrid[0:24, 0:24]
        disc = np.zeros((24, 24, 4), np.uint8)
        disc[(yy - 11.5) ** 2 + (xx - 11.5) ** 2 < 144] = (*RED, 255)
        side = view(24, 30, [(8, 0, 16, 26, RED), (0, 26, 24, 30, LEAF)])
        vol = carve(top=disc, side=side, front=side, back=side, rounded=True)
        self.assertEqual(int((vol[0, ..., 3] > 0).sum()), int((disc[..., 3] > 0).sum()))
        mid = vol[vol.shape[0] // 2, ..., 3] > 0
        ys, xs = np.nonzero(mid)
        self.assertFalse(mid[ys.min(), xs.min()], "the tower should carve round, not square")

    def test_no_body_colour_ring_around_a_narrower_cabin_top(self):
        # The outlined cabin's top row is a pixel shorter, so the slice below exposes a 1-px
        # ledge. It took the top view's body colour: a red ring around the roof.
        L, W = 48, 24
        top = view(W, L, [(0, 0, W, L, RED), (4, 10, W - 4, 38, DRK)])
        side = view(L, 18, [(0, 7, L, 15, RED), (10, 1, 37, 7, DRK), (5, 13, 13, 18, TYR), (35, 13, 43, 18, TYR)])
        front = view(W, 18, [(0, 7, W, 15, RED), (4, 1, W - 4, 7, DRK), (1, 13, 4, 18, TYR), (W - 4, 13, W - 1, 18, TYR)])
        views = shared_palette([strip_outline(crop(outlined(v)))[0] for v in (top, side, front, front)], 24)
        vol = carve(*views)
        red = (vol[..., 0] > 150) & (vol[..., 1] < 80) & (vol[..., 3] > 0)
        solid = (vol[..., 3] > 0).sum((1, 2))
        above_body = np.arange(len(solid)) > np.flatnonzero(solid == solid.max()).max()
        cabin = above_body & (solid < solid.max() // 2)          # the hood slice is still body-sized
        self.assertTrue(cabin.any())
        self.assertEqual(int(red[cabin].sum()), 0)
        self.assertEqual(dark(vol), 0, "outline specks left in the corners")


    def test_steep_step_lips_take_the_facing_view_and_shade_like_walls(self):
        # A coupe's nose rises about a layer per pixel. The top view painted every step's lip, so
        # the front showed a second row of headlights above the front view's, and shade() left
        # the lips light between dark walls: stripes across every slope.
        def stairs(run):
            L, W, H = 16, 8, 6
            side = np.zeros((H, L, 4), np.uint8)
            for z in range(H):
                side[H - 1 - z, run * z:] = (*BARK, 255)       # nose LEFT: column 0 is the front
            top = view(W, L, [(0, 0, W, L, RED)])
            front = view(W, H, [(0, 0, W, H, LEAF)])
            vol = carve(top=top, side=side, front=front)
            occ = vol[..., 3] > 0
            nose = [occ[z, :, 4].nonzero()[0].max() for z in range(H)]   # front-most y per layer
            return vol, nose

        vol, nose = stairs(1)
        for z in range(vol.shape[0] - 1):
            self.assertEqual(tuple(vol[z, nose[z], 4, :3]), LEAF, f"lip of layer {z}")
        shaded = shade(vol, 0.3)
        for z in range(vol.shape[0] - 1):
            self.assertLess(int(shaded[z, nose[z], 4, :3].sum()), sum(LEAF), f"lip of layer {z} unshaded")
        vol, nose = stairs(2)                                    # a gentle slope (a hood) stays a top
        for z in range(vol.shape[0] - 1):
            self.assertEqual(tuple(vol[z, nose[z], 4, :3]), RED, f"top of layer {z}")


class SculptByPartsTests(unittest.TestCase):
    # Carving a soft 4-view character projected two noisy drawings onto every wall and left
    # specks at 45 degrees. Sculpting parts and painting features only where they face fixes it.
    def test_part_rows_reads_both_views_on_one_ground(self):
        front = np.zeros((4, 10), bool)
        front[0, 3:7] = True                       # head, top row of the drawing
        front[1:, 1:9] = True
        side = np.zeros((5, 6), bool)              # one row taller, nose LEFT
        side[0, 2] = side[1, 1:3] = True           # a tuft and a nose at the front (column 0 side)
        side[2:, 0:6] = True
        vol = blank(5, 6, 10)
        rows = part_rows(vol, front, side)
        self.assertEqual(rows[0], (0, 1, 8, 0, 5))
        self.assertEqual(rows[-1], (3, 3, 6, 3, 4))   # side columns 1..2 are y 4..3: the front
        self.assertNotIn(4, [r[0] for r in rows])     # the tuft only the side view shows
        self.assertEqual(part_rows(vol, front, side, z=(3, 3), x=(0, 4)), [(3, 3, 4, 3, 4)])

    def test_sculpt_keeps_the_spans_and_rounds_the_corners(self):
        m = sculpt(blank(1, 6, 10), [(0, 2, 7, 1, 4)])[0]
        ys, xs = np.nonzero(m)
        self.assertEqual((xs.min(), xs.max(), ys.min(), ys.max()), (2, 7, 1, 4))
        self.assertTrue(m[2:4, 2:8].all(), "the full width at the middle depth")
        self.assertFalse(m[1, 2] or m[4, 7], "corners cut")

    def test_facing_and_decal_stay_on_their_side(self):
        box = np.zeros((3, 4, 5), bool)
        box[:, :, :] = True
        self.assertTrue(facing(box, "front")[:, 3].all() and not facing(box, "front")[:, :3].any())
        self.assertEqual(int(facing(box, "back", depth=2).sum()), 3 * 2 * 5)
        self.assertTrue(facing(box, "left")[:, :, 0].all() and not facing(box, "left")[:, :, 1:].any())
        self.assertTrue(facing(box, "top")[2].all() and not facing(box, "top")[:2].any())
        vol = blank(3, 4, 5)
        vol[box] = (*LEAF, 255)
        front = np.zeros((3, 5, 4), np.uint8)
        front[..., 3] = 255
        front[...] = (*LEAF, 255)
        front[1, 1] = (*DRK, 255)                  # an eye on the middle row
        front[1, 3] = (*RED, 255)
        painted = decal(vol, front, box, "front", colours=[DRK], flat=TYR)
        self.assertEqual(int(painted.sum()), 1)
        self.assertEqual(tuple(vol[1, 3, 1, :3]), TYR)  # z = 1, the front layer, x = 1
        decal(vol, front, box, "front")
        self.assertEqual(tuple(vol[1, 3, 3, :3]), RED)
        rest = vol[:, :3, :, :3].reshape(-1, 3)
        self.assertTrue((rest == LEAF).all(), "nothing runs round to the sides or the back")


def posts(width):
    v = np.zeros((12, 12, 12, 4), np.uint8)
    v[:2, 2:10, 2:10] = (*BARK, 255)
    v[2:10, 2:2 + width, 2:2 + width] = (*BARK, 255)
    v[2:10, 10 - width:10, 10 - width:10] = (*BARK, 255)
    v[10:, 2:10, 2:10] = (*RED, 255)
    return v


class ThinPartTests(unittest.TestCase):
    def test_sampling_includes_frames_after_preview_limit(self):
        solid = blank(5, 12, 12)
        solid[:] = (*BARK, 255)
        last = solid.copy()
        last[2] = 0
        last[2, 5:7, 5:7] = (*BARK, 255)
        last[4] = 0  # Intentional empty layers must not count as missed.
        with tempfile.TemporaryDirectory() as directory:
            sheet = Path(directory) / "late_slices.png"
            save_sheet([solid] * 12 + [last], sheet)
            cmd = [sys.executable, str(SCRIPTS / "stack.py"), str(sheet), "--no-viewer", "--scale", "1"]
            for squash, expected in (("0.4", [2]), ("0.75", [])):
                report = json.loads(subprocess.check_output([*cmd, "--squash", squash]))
                self.assertEqual(report.get("missed_slices", []), expected)

    def test_one_pixel_posts_are_flagged(self):
        # The geometric check is independent of squash. Sampled visibility is tested below.
        self.assertEqual(thin_runs(posts(1)[..., 3] > 0), [(2, 9)])
        self.assertEqual(thin_runs(posts(2)[..., 3] > 0), [])

    def test_low_squash_can_hide_even_a_two_pixel_post(self):
        vol = blank(40, 12, 12)
        vol[:, 5:7, 5:7] = (*BARK, 255)
        with tempfile.TemporaryDirectory() as directory:
            sheet = Path(directory) / "pole_slices.png"
            save_sheet(vol, sheet)
            for squash, expected in (("0.4", list(range(40))), ("0.75", [])):
                run = subprocess.check_output([sys.executable, str(SCRIPTS / "stack.py"), str(sheet),
                                               "--squash", squash, "--dirs", "16", "--no-viewer"])
                self.assertEqual(json.loads(run).get("missed_slices", []), expected)

    def test_warning_reaches_the_report(self):
        with tempfile.TemporaryDirectory() as directory:
            sheet = Path(directory) / "posts_slices.png"
            save_sheet(posts(1), sheet)
            report = json.loads(subprocess.check_output([sys.executable, str(SCRIPTS / "stack.py"), str(sheet)]))
        self.assertTrue(any("1-px-thin" in w for w in report["warnings"]), report["warnings"])


class SheetTests(unittest.TestCase):
    def test_fixed_angle_and_turntable_can_be_requested_together(self):
        pose = posts(2)
        with tempfile.TemporaryDirectory() as directory:
            sheet = Path(directory) / "posts_slices.png"
            save_sheet([pose, pose[::-1]], sheet)
            for flag in ("--gif", "--all"):
                with self.subTest(flag=flag):
                    cmd = [sys.executable, str(SCRIPTS / "stack.py"), str(sheet), flag, "--gif-angle", "0",
                           "--scale", "1", "--no-viewer", "--name", flag[2:]]
                    files = json.loads(subprocess.check_output(cmd))["files"]
                    self.assertEqual(Path(files["animation_gif"]).name, flag[2:] + "_animation.gif")
                    self.assertEqual(Path(files["gif"]).name, flag[2:] + "_turntable.gif")
                    with Image.open(files["animation_gif"]) as fixed:
                        self.assertEqual(fixed.n_frames, 2)
                    with Image.open(files["gif"]) as turns:
                        self.assertGreater(turns.n_frames, 2)

    def test_bounce_keeps_pose_order_and_camera(self):
        pose = blank(7, 8, 6)
        pose[:6, 1:7, 1:5] = (*LEAF, 255)
        pose[2:4, 6, 2] = (*RED, 255)
        frames = [pose, np.roll(pose, 1, axis=0), pose]
        with tempfile.TemporaryDirectory() as directory:
            sheet = Path(directory) / "bounce_slices.png"
            save_sheet(frames, sheet)
            rep = json.loads(subprocess.check_output([
                sys.executable, str(SCRIPTS / "stack.py"), str(sheet), "--dirs", "16",
                "--gif-angle", "0", "--fps", "8", "--no-shadow", "--scale", "1", "--bg", "#000000",
            ]))
            self.assertNotIn("glb", rep["files"])
            self.assertNotIn("obj", rep["files"])
            w, h = rep["dirs"]["frame_size"]
            with Image.open(rep["files"]["dirs"]) as im:
                self.assertEqual(im.size, (3 * w, 16 * h))
                cells = np.array(im).reshape(16, h, 3, w, 4)
            for i in range(16):
                np.testing.assert_array_equal(cells[i, :, 1], np.roll(cells[i, :, 0], -1, axis=0))
                np.testing.assert_array_equal(cells[i, :, 2], cells[i, :, 0])
            with Image.open(rep["files"]["gif"]) as gif:
                self.assertEqual(gif.n_frames, 3)
                elapsed = 0
                for i, frame in enumerate(frames):
                    gif.seek(i)
                    elapsed += gif.info["duration"]
                    np.testing.assert_array_equal(gif.convert("RGB"), render(frame, 0)[..., :3])
                    np.testing.assert_array_equal(cells[4, :, i], render(frame, 0))
                self.assertAlmostEqual(elapsed, 375, delta=5)

    def test_fixed_gif_fastest_browser_delay(self):
        with tempfile.TemporaryDirectory() as directory:
            sheet = Path(directory) / "flash_slices.png"
            save_sheet([posts(2), posts(3)], sheet)
            cmd = [sys.executable, str(SCRIPTS / "stack.py"), str(sheet), "--scale", "1"]
            files = json.loads(subprocess.check_output(cmd + ["--gif-angle", "0", "--fps", "50"]))["files"]
            with Image.open(files["gif"]) as gif:
                self.assertEqual(gif.n_frames, 2)
                for i in range(2):
                    gif.seek(i)
                    self.assertEqual(gif.info["duration"], 20)
            subprocess.check_output(cmd + ["--fps", "60"])

    def test_unequal_frames_are_rejected_before_packing(self):
        with tempfile.TemporaryDirectory() as directory:
            sheet = Path(directory) / "bad.png"
            for shape in ((2, 5, 4), (4, 3, 2)):
                with self.assertRaisesRegex(ValueError, "frame 1"):
                    save_sheet([blank(2, 3, 4), blank(*shape)], sheet)
                self.assertFalse(sheet.exists())

    def test_invalid_render_options_fail_cleanly(self):
        with tempfile.TemporaryDirectory() as directory:
            sheet = Path(directory) / "pole_slices.png"
            save_sheet(posts(2), sheet)
            for option in ("--spacing nan", "--ppm inf", "--outline zzzzzz", "--slice-width 6",
                           "--gif-angle nan", "--gif-angle 0 --fps 60", "--gif-angle 0 --fps 0.001",
                           "--count 0", "--frames 0", "--count 12 --slice-width 12"):
                run = subprocess.run([sys.executable, str(SCRIPTS / "stack.py"), str(sheet), *option.split()],
                                     capture_output=True, text=True)
                self.assertEqual(run.returncode, 2, option)
                self.assertNotIn("Traceback", run.stderr)

    def test_load_sheet_reads_the_stored_counts(self):
        vol = posts(2)
        with tempfile.TemporaryDirectory() as directory:
            sheet = Path(directory) / "posts_slices.png"
            save_sheet(vol, sheet)
            np.testing.assert_array_equal(load_sheet(sheet), vol)
            np.testing.assert_array_equal(load_sheet(sheet, vol.shape[0]), vol)
            with self.assertRaises(ValueError):
                load_sheet(sheet, count=7)
            with self.assertRaises(ValueError):
                load_sheet(sheet, frames=5)
            save_sheet([vol, vol[::-1]], sheet)
            frames = load_sheet(sheet)
            self.assertEqual(len(frames), 2)
            np.testing.assert_array_equal(frames[1], vol[::-1])

    def test_top_decal_centres_smaller_views(self):
        vol = blank(3, 8, 8)
        vol[:] = (*DRK, 255)
        patch = view(4, 4, [(0, 0, 4, 4, RED)])
        painted = decal(vol, patch, vol[..., 3] > 0, "top")
        ys, xs = np.nonzero(painted[-1])
        self.assertEqual((int(ys.min()), int(ys.max())), (2, 5))
        self.assertEqual((int(xs.min()), int(xs.max())), (2, 5))


class BevelAndRrectTests(unittest.TestCase):
    def test_bevel_trims_outer_corners_and_keeps_faces_and_thin_antennas(self):
        vol = blank(10, 12, 16)
        vol[1:7, 2:8, 2:8] = (*DRK, 255)      # 6x6x6 solid cube
        vol[7:10, 5, 5] = (*RED, 255)         # 1-px antenna
        vol[2:4, 9:11, 10:12] = (*LEAF, 255)  # 2x2x2 part
        vol[1:9, 2:4, 12:14] = (*BARK, 255)   # 2x2x8 post
        out = bevel(vol, passes=1)
        self.assertEqual(out[1, 2, 2, 3], 0, "3-axis outer box corner should be chamfered")
        self.assertEqual(out[1, 4, 4, 3], 255, "flat face voxel should stay intact")
        self.assertEqual(out[9, 5, 5, 3], 255, "1-px antenna tip should stay intact")
        self.assertEqual(int((out[2:4, 9:11, 10:12, 3] > 0).sum()), 8, "2x2x2 part must not be erased")
        self.assertEqual(int((out[1, 2:4, 12:14, 3] > 0).sum()), 4, "2x2 post bottom end layer must stay intact")
        self.assertEqual(int((out[8, 2:4, 12:14, 3] > 0).sum()), 4, "2x2 post top end layer must stay intact")

    def test_carve_and_stack_views_bevel_option(self):
        top = view(12, 16, [(0, 0, 12, 16, RED)])
        side = view(16, 10, [(0, 0, 16, 10, RED)])
        front = view(12, 10, [(0, 0, 12, 10, RED)])
        raw = carve(top=top, side=side, front=front, back=front, bevel=0)
        bev, _ = stack_views(top=top, side=side, front=front, back=front, strip=False, colors=0, shade_amount=0, bevel=1)
        self.assertLess(int((bev[..., 3] > 0).sum()), int((raw[..., 3] > 0).sum()))
        self.assertEqual(bev[0, 0, 0, 3], 0)
        self.assertEqual(bev[0, 8, 6, 3], 255)

    def test_rrect_rounded_hollow_bezel_and_taper(self):
        vol = blank(14, 20, 20)
        shell = rrect(vol, 2, 17, 2, 17, 1, 9, r=4, taper_bottom=2)
        bezel = rrect(vol, 2, 17, 2, 17, 10, 12, r=4, wall=2)
        paint(vol, shell, DRK)
        paint(vol, bezel, RED)
        self.assertFalse(shell[5, 2, 2], "rounded corner should be trimmed")
        self.assertTrue(shell[5, 9, 9], "interior of solid prism should be filled")
        self.assertLess(int(shell[1].sum()), int(shell[5].sum()), "taper_bottom should narrow the bottom slice")
        self.assertFalse(bezel[11, 9, 9], "hollow bezel center must stay open")
        self.assertTrue(bezel[11, 2, 9], "hollow bezel rim must be solid")

    def test_rrect_clipped_z_matches_cropped_full_prism(self):
        full = rrect(blank(16, 16, 16), 2, 13, 2, 13, 0, 12, r=3, taper_bottom=2, taper_top=2, bevel_z=2)
        clipped = rrect(blank(8, 16, 16), 2, 13, 2, 13, -3, 9, r=3, taper_bottom=2, taper_top=2, bevel_z=2)
        np.testing.assert_array_equal(clipped, full[3:11])


class NormalsEmissiveAndCliTests(unittest.TestCase):
    def test_normals_emissive_and_cli_flags(self):
        box = blank(10, 12, 12)
        box[1:9, 2:10, 2:10] = (*DRK, 255)
        box[4:6, 9, 4:6] = (255, 245, 160, 255)
        norms = compute_normals(box)
        self.assertEqual(norms.shape, box.shape)
        np.testing.assert_array_equal(norms[..., 3] > 0, box[..., 3] > 0)
        self.assertGreater(int(norms[8, 6, 6, 2]), 200, "top center normal should point +Z")
        self.assertEqual(int(norms[0, 6, 6, 3]), 0)

        em = detect_emissive(box)
        self.assertTrue((em[4:6, 9, 4:6, 3] > 0).all(), "headlights should be emissive")
        self.assertEqual(int(em[8, 6, 6, 3]), 0, "dark body must not be emissive")
        white = blank(10, 12, 12)
        white[1:9, 2:10, 2:10] = (250, 250, 250, 255)
        self.assertTrue((detect_emissive(white)[..., 3] == 0).all(), "dominant white body must not glow")

        with tempfile.TemporaryDirectory() as directory:
            sheet = Path(directory) / "truck_slices.png"
            save_sheet(trim(box), sheet)
            rep = json.loads(subprocess.check_output([
                sys.executable, str(SCRIPTS / "stack.py"), str(sheet), "--normals", "--emissive",
            ]))
            self.assertIn("normals", rep["files"])
            self.assertIn("emissive", rep["files"])
            n_vol = load_sheet(rep["files"]["normals"])
            e_vol = load_sheet(rep["files"]["emissive"])
            self.assertEqual(n_vol.shape, trim(box).shape)
            self.assertEqual(e_vol.shape, trim(box).shape)
            self.assertGreater(int((e_vol[..., 3] > 0).sum()), 0)
            with Image.open(rep["files"]["preview"]) as prev_im:
                prev = np.array(prev_im.convert("RGB"))
            dark_swatch = (prev[..., 0] < 24) & (prev[..., 1] < 26) & (prev[..., 2] < 36)
            self.assertGreater(int(dark_swatch.sum()), 1500, "preview should include the 1:1 dark delivery swatch")
            for bad_args in (["--squash", "0"], ["--spacing", "-1"], ["--fps", "0"]):
                proc = subprocess.run(
                    [sys.executable, str(SCRIPTS / "stack.py"), str(sheet), *bad_args],
                    capture_output=True, text=True,
                )
                self.assertEqual(proc.returncode, 2, f"expected exit 2 for {bad_args}")

    def test_preview_columns_fit_labels_at_scale_1(self):
        tiny = blank(4, 4, 4)
        tiny[:] = (*RED, 255)
        with tempfile.TemporaryDirectory() as directory:
            sheet = Path(directory) / "tiny_slices.png"
            save_sheet(tiny, sheet)
            rep = json.loads(subprocess.check_output([
                sys.executable, str(SCRIPTS / "stack.py"), str(sheet), "--scale", "1", "--no-viewer",
            ]))
            with Image.open(rep["files"]["preview"]) as prev:
                # Four labelled turn columns (each >= ~46 px wide + 12 px pad) must never collapse onto 14 px sprites.
                self.assertGreaterEqual(prev.width, 260)


class StackViewsAndShadingTests(unittest.TestCase):
    def test_stack_views_and_auto_outline_metadata(self):
        L, W = 24, 14
        top = outlined(view(W, L, [(0, 0, W, L, RED), (3, 6, W - 3, 18, DRK)]))
        side = outlined(view(L, 10, [(0, 4, L, 10, RED), (6, 0, 18, 4, DRK)]))
        front = outlined(view(W, 10, [(0, 4, W, 10, RED), (3, 0, W - 3, 4, DRK)]))
        vol, outline = stack_views(top=top, side=side, front=front, back=front, shade_amount=0.2)
        self.assertEqual(outline, "#0f0f14")
        self.assertEqual(dark(vol), 0, "stack_views should strip the 1-px dark view outline")
        with tempfile.TemporaryDirectory() as directory:
            sheet = Path(directory) / "car_slices.png"
            save_sheet(trim(vol), sheet, outline=outline)
            rep_auto = json.loads(subprocess.check_output([
                sys.executable, str(SCRIPTS / "stack.py"), str(sheet),
            ]))
            self.assertEqual(rep_auto["render"]["outline"], "#0f0f14")
            viewer_html = Path(rep_auto["files"]["viewer"]).read_text(encoding="utf-8")
            for needle in ('data-mode="scan"', 'data-mode="exploded"', 'id="exportBtn"', 'id="recBtn"',
                           'id="ag"', 'buildVolume', 'ensureScratch', 'guessCount', 'lightPools', '"outline": "#0f0f14"'):
                self.assertIn(needle, viewer_html)
            rep_none = json.loads(subprocess.check_output([
                sys.executable, str(SCRIPTS / "stack.py"), str(sheet), "--outline", "none", "--no-viewer",
            ]))
            self.assertEqual(rep_none["render"]["outline"], "none")
            self.assertNotIn("viewer", rep_none["files"])

    def test_shade_cool_hue_shift_and_neutral_mode(self):
        vol = np.zeros((6, 6, 6, 4), np.uint8)
        vol[:] = (220, 220, 220, 255)
        cool = shade(vol, amount=0.25, cool=0.25)
        r, g, b = (int(v) for v in cool[0, 0, 2, :3])     # lower wall voxel
        self.assertLess(r, g)
        self.assertLess(g, b)
        self.assertLess(b, 220)
        self.assertEqual(tuple(cool[5, 2, 2, :3]), (220, 220, 220), "exposed top stays unshaded")
        neutral = shade(vol, amount=0.25, cool=0.0)
        nr, ng, nb = (int(v) for v in neutral[0, 0, 2, :3])
        self.assertEqual((nr, ng, nb), (nr, nr, nr))


if __name__ == "__main__":
    unittest.main()
