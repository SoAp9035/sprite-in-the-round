# /// script
# requires-python = ">=3.9"
# dependencies = ["numpy>=1.22", "pillow>=9.1", "playwright"]
# ///
"""Offline browser regression tests. Run with uv run evals/check_viewer.py (Chrome installed)."""
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest

import numpy as np
from PIL import Image
from playwright.sync_api import sync_playwright

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))
from voxlib import blank, lathe, load, save_sheet, strip_outline  # noqa: E402


def export(folder, name, frames, *options):
    path = folder / f"{name}_slices.png"
    save_sheet(frames, path, outline="#28141e")
    result = subprocess.check_output([sys.executable, str(ROOT / "scripts" / "stack.py"),
                                      str(path), "--dirs", "16", *options])
    return json.loads(result)["files"]


class ViewerTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        temp = tempfile.TemporaryDirectory()
        cls.addClassCleanup(temp.cleanup)
        cls.folder = Path(temp.name)
        mushroom, _ = strip_outline(load(ROOT / "evals/files/mushroom.png"))
        pose = lathe(mushroom, wrap=60)
        rest = np.pad(pose, ((0, 1), (0, 0), (0, 0), (0, 0)))
        jump = np.roll(rest, 1, axis=0)
        cls.anim = export(cls.folder, "bounce", [rest, jump, rest], "--fps", "8")
        lamp = blank(40, 12, 12)
        lamp[:, 5:7, 5:7] = (45, 56, 78, 255)
        lamp[:3, 2:10, 2:10] = (35, 40, 45, 255)
        lamp[-12:, 2:10, 2:10] = (245, 200, 60, 255)
        cls.lamp = export(cls.folder, "lamp", lamp, "--squash", ".4", "--spacing", ".73")
        driver = sync_playwright().start()
        cls.addClassCleanup(driver.stop)
        cls.browser = driver.chromium.launch(channel=os.environ.get("PLAYWRIGHT_CHANNEL", "chrome"))
        cls.addClassCleanup(cls.browser.close)

    def setUp(self):
        self.page = self.browser.new_page()
        self.addCleanup(self.page.close)
        self.page.set_default_timeout(5000)
        self.errors = []
        self.page.on("pageerror", lambda error: self.errors.append(str(error)))

    def tearDown(self):
        self.assertFalse(self.errors)

    def open_viewer(self, files):
        self.page.goto(Path(files["viewer"]).as_uri())
        self.page.wait_for_function("document.querySelector('#readout').textContent.length > 0")

    def test_early_first_callback_and_frame_scrubbing(self):
        # Force a first callback older than the script start after the sheet loads.
        self.page.add_init_script("""
          const schedule = window.requestAnimationFrame.bind(window);
          window.requestAnimationFrame = cb => {
            window.requestAnimationFrame = schedule;
            return schedule(function first() {
              if (!document.querySelector('#meta').textContent.includes('slices')) return schedule(first);
              cb(0);
            });
          };
        """)
        self.open_viewer(self.anim)
        page = self.page
        page.click("#spinBtn")
        page.locator("#frame").evaluate("""el => {
          el.value = 2;
          el.dispatchEvent(new Event('input'));
        }""")
        page.wait_for_function("document.querySelector('#frameO').value === '2/3'")
        self.assertFalse(page.is_checked("#play"))
        page.fill("#fps", "-1")
        page.check("#play")
        page.wait_for_function("document.querySelector('#frameO').value === '3/3'")

    def test_unlit_downloads_match_python(self):
        for files in (self.lamp, self.anim):
            self.open_viewer(files)
            self.page.uncheck("#lt")
            with self.page.expect_download() as download:
                self.page.click("#exportBtn")
            with Image.open(download.value.path()) as actual, Image.open(files["dirs"]) as expected:
                np.testing.assert_array_equal(actual.convert("RGBA"), expected)

    def test_fit_after_resize_and_explosion(self):
        self.open_viewer(self.lamp)
        self.page.click("#spinBtn")
        for width, height in ((1280, 720), (390, 844), (844, 390)):
            self.page.set_viewport_size({"width": width, "height": height})
            for mode in ("turntable", "exploded"):
                self.page.click(f'[data-mode="{mode}"]')
                # Inspect opaque pixels at both extremes. The canvas includes transparent
                # space for the sun and can legitimately extend beyond the stage.
                visible = self.page.evaluate("""() => {
                  for (const p of [0, Math.PI / 1.8]) {
                    phase = p;
                    drawCurrent();
                    const rect = cv.getBoundingClientRect(), box = stage.getBoundingClientRect();
                    const zoom = +$('zm').value;
                    let count = 0;
                    for (let i = 0; i < scratch.out.length / 4; i++) {
                      if (scratch.out[i * 4 + 3] !== 255) continue;
                      count++;
                      const x = rect.left + (i % scratch.cw) * zoom;
                      const y = rect.top + Math.floor(i / scratch.cw) * zoom;
                      if (x < box.left || y < box.top || x + zoom > box.right || y + zoom > box.bottom)
                        return false;
                    }
                    if (!count) return false;
                  }
                  return true;
                }""")
                self.assertTrue(visible, (width, height, mode))

    def test_standalone_sheet_metadata(self):
        self.page.goto((ROOT / "assets/viewer.html").as_uri())
        self.page.set_input_files("#file", self.folder / "bounce_slices.png")
        self.page.wait_for_function("document.querySelector('#frame').max === '3'")
        self.assertEqual(self.page.input_value("#cnt"), "17")
        self.assertEqual(self.page.input_value("#oc"), "#28141e")
        self.assertTrue(self.page.is_checked("#ol"))

    def test_recording_fits_turntable_then_restores_exploded_zoom(self):
        self.open_viewer(self.lamp)
        page = self.page
        turn_zoom = page.input_value("#zm")
        page.click('[data-mode="exploded"]')
        exploded_zoom = page.input_value("#zm")
        self.assertNotEqual(turn_zoom, exploded_zoom)
        page.click("#recBtn")
        capture_zoom = page.input_value("#zm")
        self.assertEqual(page.get_attribute('[data-mode="turntable"]', "aria-pressed"), "true")
        self.assertTrue(page.is_disabled('[data-mode="scan"]'))
        page.click("#recBtn")  # cancel
        self.assertEqual(capture_zoom, turn_zoom)
        self.assertEqual(page.input_value("#zm"), exploded_zoom)
        self.assertEqual(page.get_attribute('[data-mode="exploded"]', "aria-pressed"), "true")
        self.assertTrue(page.is_enabled('[data-mode="scan"]'))

    def test_long_recording_can_be_declined_or_saved_early(self):
        self.open_viewer(self.anim)
        page = self.page
        page.click('[data-mode="scan"]')
        page.fill("#fps", "0.05")
        with page.expect_event("dialog") as warning:
            page.once("dialog", lambda dialog: dialog.dismiss())
            page.click("#recBtn")
        self.assertIn("60 seconds", warning.value.message)
        self.assertEqual(page.get_attribute('[data-mode="scan"]', "aria-pressed"), "true")
        self.assertTrue(page.is_hidden("#saveBtn"))

        page.once("dialog", lambda dialog: dialog.accept())
        page.click("#recBtn")
        page.wait_for_function("document.querySelector('#recBtn').textContent !== 'Cancel (0%)'")
        with page.expect_download() as download:
            page.click("#saveBtn")
        self.assertIn("_partial.", download.value.suggested_filename)
        self.assertGreater(download.value.path().stat().st_size, 0)
        self.assertTrue(page.is_hidden("#saveBtn"))
        self.assertEqual(page.get_attribute('[data-mode="scan"]', "aria-pressed"), "true")

    def test_paused_pose_completes_a_turn_even_at_low_fps(self):
        self.open_viewer(self.anim)
        page = self.page
        page.uncheck("#play")
        page.fill("#fps", "0.05")
        page.click('[data-mode="exploded"]')
        with page.expect_download(timeout=10000) as download:
            page.click("#recBtn")
        self.assertIn("_360.", download.value.suggested_filename)
        self.assertGreater(download.value.path().stat().st_size, 0)
        self.assertEqual(page.get_attribute('[data-mode="exploded"]', "aria-pressed"), "true")
        self.assertTrue(page.is_enabled('[data-mode="scan"]'))

    def test_resize_defers_auto_fit_until_recording_stops(self):
        page = self.page
        page.set_viewport_size({"width": 844, "height": 390})
        self.open_viewer(self.lamp)
        page.click("#recBtn")
        initial = page.evaluate("[cv.width, cv.height]")
        page.set_viewport_size({"width": 1600, "height": 1080})
        # Wait for both resize observation and the next capture frame.
        page.evaluate("new Promise(done => requestAnimationFrame(() => requestAnimationFrame(() => done())))")
        resized = page.evaluate("[cv.width, cv.height]")
        page.click("#recBtn")
        page.wait_for_function("w => cv.width > w", arg=initial[0])
        self.assertEqual(resized, initial)


if __name__ == "__main__":
    unittest.main()
