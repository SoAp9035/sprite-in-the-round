#!/usr/bin/env python3
# /// script
# requires-python = ">=3.9"
# dependencies = ["numpy>=1.22", "pillow>=9.1"]
# ///
"""Render a sprite-stack slice sheet so you can check it, and export it.

A slice sheet is one row of equal slices, the ground slice on the left. Each slice is a top-down
picture of one 1-px layer with the object's front facing down (+y), on a transparent background.
An animated stack has one such row per frame (--frames N), all the same size, first frame on top.

usage: stack.py SLICES.png [--count N | --slice-width W] [--frames F] [options]

writes (next to the sheet unless -o):
  NAME_preview.png    always: labelled 8 turns of the stack, then bottom row with flat views
                      (front, side, back, top), an exploded stack, and 1:1 light/dark swatches;
                      with frames, one row of 8 turns per frame (first 12 frames)
  NAME.glb            static sheet: coloured surface mesh, Y up, front +Z, 16 art pixels per metre
                      (--ppm N, or --height M to make the mesh M metres tall)
  NAME.obj            the same mesh as OBJ + NAME.mtl + NAME_palette.png (unless --no-obj)
  NAME_dirsN.png      --dirs N: N facings, frame i faces i*360/N deg clockwise from right
                      (8 per row; with frames, one row per facing and one column per frame)
  NAME_normals.png    --normals: matching 3D Sobel normal-map slice strip for 2D lighting shaders
  NAME_emissive.png   --emissive: matching auto-detected emissive accent mask slice strip
  NAME_turntable.gif  --gif (with frames, it plays the animation while turning)
  NAME_animation.gif  --gif-angle DEG: play each pose once per loop from a fixed preview angle
  NAME_viewer.html    self-contained, drag to turn, plays frames (unless --no-viewer)
  NAME.vox            --vox: MagicaVoxel model (max 256 per side); NAME_fK.vox per frame
  --all = --dirs 16 --gif --vox

examples:
  stack.py car_slices.png --count 15
  stack.py car_slices.png --count 15 --outline '#14182e' --all
  stack.py cat_walk_slices.png --count 18 --frames 4 --fps 8 --gif

Prints one JSON object on stdout: sizes, files and warnings worth acting on.
Exit codes: 0 ok, 2 bad arguments.
"""
import argparse, base64, io, json, math, os, struct, sys

import numpy as np
from PIL import Image, ImageDraw, PngImagePlugin

SHX, SHY, SHADOW_A = 0.5, 0.5, 70   # cast shadow per layer (px right, px down), shadow alpha
EPS = 1e-6
HERE = os.path.dirname(os.path.abspath(__file__))


def fail(msg):
    print("error: " + msg, file=sys.stderr)
    sys.exit(2)


def rnd(v):  # round half up, same as JS Math.floor(v + .5)
    return int(math.floor(v + 0.5))


def hexrgb(s):
    s = s.removeprefix("#")
    if len(s) != 6 or any(c not in "0123456789abcdefABCDEF" for c in s):
        fail(f"colour must be #rrggbb, got {s!r}")
    return tuple(int(s[i:i + 2], 16) for i in (0, 2, 4))


def dilate4(m):
    o = m.copy()
    o[1:] |= m[:-1]; o[:-1] |= m[1:]; o[:, 1:] |= m[:, :-1]; o[:, :-1] |= m[:, 1:]
    return o


def _slice_samples(W, D, deg, squash, pad=0, shx=0):
    """Map the rotated slice back to the source pixels sampled at this angle."""
    diag = int(math.ceil(math.hypot(W, D))) + 2
    gh = max(1, int(math.ceil(diag * squash)))
    cw = diag + 2 * pad + shx
    cx = pad + (diag - W) // 2 + W / 2
    a = math.radians(deg)
    cs, sn = math.cos(a), math.sin(a)
    PX, PY = np.meshgrid(np.arange(cw) + 0.5 - cx, (np.arange(gh) + 0.5 - gh / 2) / squash)
    sx = np.floor(PX * cs + PY * sn + W / 2 + EPS).astype(int)
    sy = np.floor(-PX * sn + PY * cs + D / 2 + EPS).astype(int)
    valid = (sx >= 0) & (sx < W) & (sy >= 0) & (sy < D)
    return np.clip(sy, 0, D - 1), np.clip(sx, 0, W - 1), valid


def render(vol, deg, squash=0.75, spacing=1.0, outline=None, shadow=False, *, missed=None):
    """Draw the stack turned by deg (clockwise on screen; 0 = front facing down/toward the
    camera). Every slice is turned about its centre with nearest-neighbour sampling, squashed
    vertically, then lifted round(z * spacing) px. Same canvas size for every angle."""
    H, D, W = vol.shape[:3]
    pad = 2
    lift = rnd((H - 1) * spacing)
    shx = int(math.ceil(H * SHX)) if shadow else 0
    shy = int(math.ceil(H * SHY * squash)) if shadow else 0
    sy, sx, valid = _slice_samples(W, D, deg, squash, pad, shx)
    gh, cw = valid.shape
    ch = gh + lift + 2 * pad + shy
    base = ch - pad - shy - gh
    img = np.zeros((ch, cw, 4), np.uint8)
    shad = np.zeros((ch, cw), bool)
    for z in range(H):
        layer = vol[z][sy, sx]
        m = valid & (layer[..., 3] > 0)
        if not m.any():
            if missed is not None and vol[z, ..., 3].any():
                missed.add(z)
            continue
        r0 = base - rnd(z * spacing)
        img[r0:r0 + gh][m] = layer[m]
        if shadow:
            ox, oy = rnd(z * SHX), rnd(z * SHY * squash)
            shad[base + oy:base + oy + gh, ox:] |= m[:, :cw - ox]
    obj = img[..., 3] > 0
    if outline is not None:
        img[dilate4(obj) & ~obj] = (*outline, 255)
    if shadow:
        img[shad & (img[..., 3] == 0)] = (0, 0, 0, SHADOW_A)
    return img


def elevations(vol):
    """Flat views of the volume, drawn like a model sheet: front, side (front to the LEFT), back, top."""
    occ = vol[..., 3] > 0
    H, D, W = occ.shape

    def first(axis, from_end):
        o = np.flip(occ, axis) if from_end else occ
        idx = o.argmax(axis)
        hit = o.any(axis)
        if from_end:
            idx = occ.shape[axis] - 1 - idx
        return idx, hit

    out = []
    i, hit = first(1, True)                                  # front: nearest +y voxel, [z, x]
    z, x = np.indices((H, W))
    out.append(np.where(hit[..., None], vol[z, i, x], 0)[::-1])
    i, hit = first(2, True)                                  # side from +x: [z, y], front on the left
    z, y = np.indices((H, D))
    out.append(np.where(hit[..., None], vol[z, y, i], 0)[::-1, ::-1])
    i, hit = first(1, False)                                 # back: nearest -y voxel, mirrored
    z, x = np.indices((H, W))
    out.append(np.where(hit[..., None], vol[z, i, x], 0)[::-1, ::-1])
    i, hit = first(0, True)                                  # top: highest voxel, [y, x]
    y, x = np.indices((D, W))
    out.append(np.where(hit[..., None], vol[i, y, x], 0))
    return [o.astype(np.uint8) for o in out]


def on_bg(img, bg):
    a = img[..., 3:4] / 255.0
    return (img[..., :3] * a + np.array(bg) * (1 - a)).astype(np.uint8)


def upscale(rgb, k):
    return rgb.repeat(k, 0).repeat(k, 1)


def compute_normals(vol):
    """Estimate outward 3D unit normals per occupied voxel via separable 3D Sobel, packed as RGBA uint8."""
    occ = (vol[..., 3] > 0).astype(np.float32)
    p = np.pad(occ, 1, mode="constant", constant_values=0.0)
    sx = lambda a: a[:, :, :-2] + 2.0 * a[:, :, 1:-1] + a[:, :, 2:]
    sy = lambda a: a[:, :-2, :] + 2.0 * a[:, 1:-1, :] + a[:, 2:, :]
    sz = lambda a: a[:-2, :, :] + 2.0 * a[1:-1, :, :] + a[2:, :, :]
    nz = sx(sy(p[:-2, :, :] - p[2:, :, :]))
    ny = sx(sz(p[:, :-2, :] - p[:, 2:, :]))
    nx = sy(sz(p[:, :, :-2] - p[:, :, 2:]))
    mag = np.sqrt(nx * nx + ny * ny + nz * nz)
    zero = mag < 1e-5
    nz = np.where(zero, 1.0, nz)
    mag = np.where(zero, 1.0, mag)
    nx, ny, nz = nx / mag, ny / mag, nz / mag
    out = np.zeros_like(vol)
    solid = vol[..., 3] > 0
    out[solid, 0] = np.clip(np.round((nx[solid] * 0.5 + 0.5) * 255.0), 0, 255).astype(np.uint8)
    out[solid, 1] = np.clip(np.round((ny[solid] * 0.5 + 0.5) * 255.0), 0, 255).astype(np.uint8)
    out[solid, 2] = np.clip(np.round((nz[solid] * 0.5 + 0.5) * 255.0), 0, 255).astype(np.uint8)
    out[solid, 3] = 255
    return out


def detect_emissive(vol):
    """Detect small bright/vivid surface accents (headlights, windows, lamps, neon) as an RGBA volume."""
    solid = vol[..., 3] > 0
    out = np.zeros_like(vol)
    if not solid.any():
        return out
    p = np.pad(solid, 1, mode="constant", constant_values=False)
    surface = solid & ~(
        p[:-2, 1:-1, 1:-1] & p[2:, 1:-1, 1:-1]
        & p[1:-1, :-2, 1:-1] & p[1:-1, 2:, 1:-1]
        & p[1:-1, 1:-1, :-2] & p[1:-1, 1:-1, 2:]
    )
    surf_count = int(surface.sum())
    if surf_count == 0:
        return out
    rgb = vol[..., :3].astype(np.float32)
    r, g, b = rgb[..., 0], rgb[..., 1], rgb[..., 2]
    luma = 0.299 * r + 0.587 * g + 0.114 * b
    max_c = np.maximum(np.maximum(r, g), b)
    min_c = np.minimum(np.minimum(r, g), b)
    sat = (max_c - min_c) / np.maximum(max_c, 1.0)
    cand = surface & (
        ((luma >= 180.0) & ((sat >= 0.30) | (luma >= 232.0)))
        | ((max_c >= 215.0) & (sat >= 0.62) & (luma >= 110.0))
    )
    if not cand.any():
        return out
    surf_rgb = vol[surface, :3]
    surf_keys = (
        (surf_rgb[:, 0].astype(np.uint32) << 16)
        | (surf_rgb[:, 1].astype(np.uint32) << 8)
        | surf_rgb[:, 2].astype(np.uint32)
    )
    uniq, counts = np.unique(surf_keys, return_counts=True)
    dominant = set(int(k) for k, c in zip(uniq, counts) if c / surf_count > 0.14)
    cz, cy, cx = np.nonzero(cand)
    cand_rgb = vol[cz, cy, cx, :3]
    cand_keys = (
        (cand_rgb[:, 0].astype(np.uint32) << 16)
        | (cand_rgb[:, 1].astype(np.uint32) << 8)
        | cand_rgb[:, 2].astype(np.uint32)
    )
    keep = np.array([int(k) not in dominant for k in cand_keys], dtype=bool)
    if keep.any():
        out[cz[keep], cy[keep], cx[keep]] = vol[cz[keep], cy[keep], cx[keep]]
    return out


def _save_strip(vols, path):
    sheet = np.concatenate([np.concatenate(list(v), axis=1) for v in vols], axis=0)
    info = PngImagePlugin.PngInfo()
    info.add_text("slices", str(vols[0].shape[0]))
    info.add_text("frames", str(len(vols)))
    Image.fromarray(np.ascontiguousarray(sheet, np.uint8)).save(path, pnginfo=info)


def _check_unshown_frames(vols, angles, squash, missed):
    """Reuse each angle's sampled pixels across poses without rendering extra preview rows."""
    D, W = vols[0].shape[1:3]
    masks = []
    for deg in angles:
        sy, sx, valid = _slice_samples(W, D, deg, squash)
        sampled = np.zeros((D, W), bool)
        sampled[sy[valid], sx[valid]] = True
        masks.append(sampled)
    for vol in vols:
        occupied = vol[..., 3] > 0
        filled = occupied.any(axis=(1, 2))
        for sampled in masks:
            visible = occupied[:, sampled].any(axis=1)
            missed.update(np.flatnonzero(filled & ~visible).tolist())


def build_preview(vols, squash, spacing, outline, shadow, bg, scale=0, *, missed=None):
    """Build labelled preview PNG: 8 turns (+ per-frame rows), then flat views, exploded stack, and 1:1 swatches."""
    F = len(vols)
    vol = vols[0]
    shown = min(F, 12)
    angles = list(range(0, 360, 45))
    turns = [[on_bg(render(vols[fi], d, squash, spacing, outline, shadow, missed=missed), bg) for d in angles]
             for fi in range(shown)]
    if missed is not None and shown < F:
        _check_unshown_frames(vols[shown:], angles, squash, missed)
    ch, cw = turns[0][0].shape[:2]
    per, nrow = (4, 2) if F == 1 else (8, shown)
    k = scale or max(1, min(10, round(1520 / max(per * cw, 1))))
    pad, lbl_h = 12, 16
    probe = ImageDraw.Draw(Image.new("RGB", (1, 1)))
    tw = lambda s: int(math.ceil(probe.textbbox((0, 0), s)[2]))
    turn_lbls = [f"{a} deg" if F == 1 else f"f{shown - 1} {a} deg" for a in angles]
    cell_w, cell_h = cw * k, ch * k
    col_w = max(cell_w, max(tw(s) for s in turn_lbls) + 4)
    row_h = lbl_h + cell_h + pad
    turns_w = pad + per * (col_w + pad)
    turns_h = pad + nrow * row_h

    # Bottom row: flat orthographic views + exploded view + 1:1 light/dark delivery swatches
    flat_names = ("FRONT", "SIDE", "BACK", "TOP")
    flats_raw = [on_bg(e, bg) for e in elevations(vol)]
    exploded_raw = on_bg(render(vol, 35, squash, max(2.2, spacing * 2.2), outline, False), bg)
    nat_light = on_bg(render(vol, 35, squash, spacing, outline, shadow), (245, 243, 238))
    nat_dark = on_bg(render(vol, 35, squash, spacing, outline, False), (18, 21, 31))

    sw_w = max(nat_light.shape[1] + 16, 68)
    sw_h = max(nat_light.shape[0] + 16, 56)
    swatches_lbl = f"1:1 LIGHT / DARK ({nat_light.shape[1]}x{nat_light.shape[0]})"
    swatches_w = max(sw_w * 2 + pad, tw(swatches_lbl) + 4)
    exp_lbl = f"EXPLODED ({vol.shape[0]})"
    exp_k = max(1, min(k, max(cell_h, 120) // max(exploded_raw.shape[0], 1)))
    exp_im = upscale(exploded_raw, exp_k)
    exp_w = max(exp_im.shape[1], tw(exp_lbl) + 4)
    avail_flat_w = max(sum(e.shape[1] for e in flats_raw), turns_w - swatches_w - exp_w - pad * 9)
    flat_k = max(1, min(k * 2, avail_flat_w // max(sum(e.shape[1] for e in flats_raw), 1)))
    flats = [upscale(e, flat_k) for e in flats_raw]
    flat_lbls = [f"{lbl} ({raw.shape[1]}x{raw.shape[0]})" for lbl, raw in zip(flat_names, flats_raw)]
    flat_ws = [max(e.shape[1], tw(lbl) + 4) for e, lbl in zip(flats, flat_lbls)]

    bottom_w = sum(w_ + pad for w_ in flat_ws) + pad + exp_w + pad * 2 + swatches_w
    bottom_h = lbl_h + max(max(e.shape[0] for e in flats), exp_im.shape[0], sw_h) + pad * 2
    total_w = max(turns_w, bottom_w + pad * 2)
    total_h = turns_h + pad + bottom_h

    img = Image.new("RGB", (total_w, total_h), bg)
    draw = ImageDraw.Draw(img)
    luma = 0.299 * bg[0] + 0.587 * bg[1] + 0.114 * bg[2]
    fg = (52, 60, 74) if luma > 128 else (210, 216, 228)
    div = tuple(int(c * 0.84) for c in bg) if luma > 128 else tuple(min(255, int(c * 1.35 + 18)) for c in bg)

    for fi, cells in enumerate(turns):
        for i, cell in enumerate(cells):
            r = fi * (2 if F == 1 else 1) + (i // per)
            c = i % per
            x0 = pad + c * (col_w + pad)
            y0 = pad + r * row_h
            lbl = f"{angles[i]} deg" if F == 1 else f"f{fi} {angles[i]} deg"
            draw.text((x0, y0), lbl, fill=fg)
            img.paste(Image.fromarray(upscale(cell, k)), (x0 + (col_w - cell_w) // 2, y0 + lbl_h))

    div_y = turns_h + pad // 2
    draw.line([(pad, div_y), (total_w - pad, div_y)], fill=div, width=1)
    by = turns_h + pad
    x = pad
    for lbl, e, fw_ in zip(flat_lbls, flats, flat_ws):
        draw.text((x, by), lbl, fill=fg)
        img.paste(Image.fromarray(e), (x, by + lbl_h))
        x += fw_ + pad

    x += pad
    draw.line([(x - pad, by), (x - pad, total_h - pad)], fill=div, width=1)
    draw.text((x, by), exp_lbl, fill=fg)
    img.paste(Image.fromarray(exp_im), (x, by + lbl_h))
    x += exp_w + pad * 2

    draw.line([(x - pad, by), (x - pad, total_h - pad)], fill=div, width=1)
    draw.text((x, by), swatches_lbl, fill=fg)
    sy = by + lbl_h
    draw.rectangle([x, sy, x + sw_w - 1, sy + sw_h - 1], fill=(245, 243, 238), outline=div)
    img.paste(Image.fromarray(nat_light), (x + (sw_w - nat_light.shape[1]) // 2, sy + (sw_h - nat_light.shape[0]) // 2))
    dx = x + sw_w + pad
    draw.rectangle([dx, sy, dx + sw_w - 1, sy + sw_h - 1], fill=(18, 21, 31), outline=(52, 58, 76))
    img.paste(Image.fromarray(nat_dark), (dx + (sw_w - nat_dark.shape[1]) // 2, sy + (sw_h - nat_dark.shape[0]) // 2))
    return img, flat_k, (cw, ch)


def write_vox(path, vol):
    H, D, W = vol.shape[:3]
    if max(H, D, W) > 256:
        return False
    occ = vol[..., 3] > 0
    inner = occ.copy()
    for ax in range(3):
        for s in (1, -1):
            sh = np.zeros_like(occ)
            src, dst = [slice(None)] * 3, [slice(None)] * 3
            src[ax], dst[ax] = (slice(1, None), slice(None, -1)) if s > 0 else (slice(None, -1), slice(1, None))
            sh[tuple(dst)] = occ[tuple(src)]
            inner &= sh
    zs, ys, xs = np.nonzero(occ & ~inner)          # surface only: hidden voxels add nothing
    cols = vol[zs, ys, xs, :3]
    pal, inv = np.unique(cols, axis=0, return_inverse=True)
    inv = inv.reshape(-1)
    if len(pal) > 255:
        q = Image.fromarray(cols[None]).quantize(255, method=Image.Quantize.MEDIANCUT, dither=Image.Dither.NONE)
        inv = np.array(q)[0].astype(int)
        pal = np.array(q.getpalette()[:765]).reshape(-1, 3)
    # MagicaVoxel: x right, y away from the viewer, z up. Our +y is the front, so flip y.
    xyzi = np.stack([xs, D - 1 - ys, zs, inv + 1], 1).astype(np.uint8).tobytes()
    rgba = np.zeros((256, 4), np.uint8)
    rgba[:len(pal), :3] = pal
    rgba[:len(pal), 3] = 255
    chunk = lambda tag, body: tag + struct.pack("<ii", len(body), 0) + body
    kids = (chunk(b"SIZE", struct.pack("<iii", W, D, H))
            + chunk(b"XYZI", struct.pack("<i", len(zs)) + xyzi)
            + chunk(b"RGBA", rgba.tobytes()))
    with open(path, "wb") as f:
        f.write(b"VOX " + struct.pack("<i", 150) + b"MAIN" + struct.pack("<ii", 0, len(kids)) + kids)
    return True


def all_warnings(vols, sheet_alpha):
    """Warnings for every frame; a message that holds for only some frames names them."""
    if len(vols) == 1:
        return warnings_for(vols[0], sheet_alpha)
    seen = {}
    for i, v in enumerate(vols):
        for w in warnings_for(v, None):
            if "slice(s) are empty" not in w:        # a walk bob leaves some frames' top layer empty
                seen.setdefault(w, []).append(i)
    union = np.max(np.stack(vols), axis=0)
    for w in warnings_for(union, None):
        if "slice(s) are empty" in w:
            seen.setdefault(w.replace("slice(s) are empty", "slice(s) are empty in every frame"), list(range(len(vols))))
    out = [w if len(f) == len(vols) else f"frame {', '.join(map(str, f))}: {w}" for w, f in seen.items()]
    soft = ((sheet_alpha > 0) & (sheet_alpha < 255)).mean()
    if soft > 0:
        out.append(f"{soft:.1%} of pixels are half-transparent; slices need alpha 0 or 255 (treated as >=128 solid)")
    return out


def thin_runs(occ, min_run=3):
    """Slice ranges (first, last) holding a part with no 2x2 block (a 1-px post, rope, antenna or
    rail) for at least min_run slices in a row. Turned slices are sampled once per screen pixel,
    so such a part falls between samples at some angles and blinks in and out as the stack turns."""
    flags = []
    for s in occ:
        b = s[:-1, :-1] & s[1:, :-1] & s[:-1, 1:] & s[1:, 1:]
        block = np.zeros_like(s)
        for dy in (0, 1):
            for dx in (0, 1):
                block[dy:dy + b.shape[0], dx:dx + b.shape[1]] |= b
        if not (s & ~block).any():
            flags.append(False)
            continue
        big = s.size
        lab = np.where(s, np.arange(big).reshape(s.shape), big)
        while True:                                   # 4-connected parts by min-label propagation
            new = lab.copy()
            new[1:] = np.minimum(new[1:], lab[:-1]); new[:-1] = np.minimum(new[:-1], lab[1:])
            new[:, 1:] = np.minimum(new[:, 1:], lab[:, :-1]); new[:, :-1] = np.minimum(new[:, :-1], lab[:, 1:])
            new = np.where(s, new, big)
            if (new == lab).all():
                break
            lab = new
        flags.append(bool(np.setdiff1d(np.unique(lab[s]), np.unique(lab[s & block])).size))
    runs, start = [], None
    for z, t in enumerate(flags + [False]):
        if t and start is None:
            start = z
        elif not t and start is not None:
            if z - start >= min_run:
                runs.append((start, z - 1))
            start = None
    return runs


def warnings_for(vol, sheet_alpha):
    H, D, W = vol.shape[:3]
    occ = vol[..., 3] > 0
    w = []
    filled = np.flatnonzero(occ.any((1, 2)))
    if not len(filled):
        return ["the sheet is empty"]
    if filled[0] > 0:
        w.append(f"the bottom {filled[0]} slice(s) are empty, so the object floats; drop them")
    if filled[-1] < H - 1:
        w.append(f"the top {H - 1 - filled[-1]} slice(s) are empty; drop them")
    soft = ((sheet_alpha > 0) & (sheet_alpha < 255)).mean() if sheet_alpha is not None else 0
    if soft > 0:
        w.append(f"{soft:.1%} of pixels are half-transparent; slices need alpha 0 or 255 (treated as >=128 solid)")
    # parts that do not touch the main body (6-neighbour connectivity)
    lab = np.where(occ, np.arange(occ.size).reshape(occ.shape), occ.size)
    for _ in range(4 * (H + D + W)):
        new = lab.copy()
        for ax in range(3):
            for s in (1, -1):
                r = np.roll(lab, s, ax)
                idx = [slice(None)] * 3
                idx[ax] = 0 if s > 0 else -1
                r[tuple(idx)] = occ.size
                new = np.minimum(new, r)
        new = np.where(occ, new, occ.size)
        if (new == lab).all():
            break
        lab = new
    ids, cnt = np.unique(lab[occ], return_counts=True)
    if len(ids) > 1:
        w.append(f"{len(ids) - 1} part(s) ({int(cnt.sum() - cnt.max())} voxels) don't touch the main body; "
                 "fine if intended (separate pieces), otherwise stray voxels")
    for z0, z1 in thin_runs(occ):
        w.append(f"slices {z0}-{z1} hold a 1-px-thin part (post, rope, antenna): fine in the GLB/OBJ, "
                 "but it can blink as a sprite stack turns. Try thicker parts and check all facings")
    ncol = len(np.unique(vol[occ][:, :3], axis=0))
    if ncol > 160:
        w.append(f"{ncol} colours: soft gradients and noise smear when turned; use a small palette "
                 "(and banded shading) instead")
    if H > 3 * max(D, W):
        w.append(f"{H} layers on a {W}x{D} footprint: very tall; check the height scale")
    if H == 1:
        w.append("only one slice: nothing to stack")
    return w


def write_gif(path, vols, fps, angle, scale, bg, squash, spacing, outline, shadow, missed):
    """Turntable by default, or one complete pose cycle from a fixed camera."""
    if angle is None:
        n = 48 if len(vols) == 1 else 96
        poses = ((int(i * 0.06 * fps) % len(vols), i * 360 / n) for i in range(n))
        duration = 60
    else:
        poses = ((i, angle) for i in range(len(vols)))
        # GIF delays are centiseconds. Round cumulative time to avoid drift at e.g. 8 fps.
        ticks = [rnd(i * 100 / fps) for i in range(len(vols) + 1)]
        duration = [10 * (end - start) for start, end in zip(ticks, ticks[1:])]
    frames = []
    for i, deg in poses:
        pixels = render(vols[i], deg, squash, spacing, outline, shadow, missed=missed)
        image = Image.fromarray(upscale(on_bg(pixels, bg), scale))
        frames.append(image.quantize(256, method=Image.Quantize.MEDIANCUT, dither=Image.Dither.NONE))
    frames[0].save(path, save_all=True, append_images=frames[1:], duration=duration, loop=0, disposal=2)


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter,
                                 usage=argparse.SUPPRESS)
    ap.add_argument("sheet")
    ap.add_argument("--count", type=int, help="number of slices in the row (sheets from voxlib.save_sheet "
                                              "store it, so it can be left out)")
    ap.add_argument("--slice-width", type=int, help="width of one slice (instead of --count)")
    ap.add_argument("--frames", type=int, help="animation frames: rows in the sheet, first on top "
                                               "(default: stored in the sheet, else 1)")
    ap.add_argument("--fps", type=float, default=8, help="animation speed in the gif and viewer (8)")
    ap.add_argument("-o", "--out", help="output folder (default: the sheet's folder)")
    ap.add_argument("--name", help="output name (default: sheet name without _slices)")
    ap.add_argument("--squash", type=float, default=0.75, help="vertical scale: 1 = straight down (0.75)")
    ap.add_argument("--spacing", type=float, default=1.0, help="screen px between slices (1)")
    ap.add_argument("--outline", default="auto",
                    help="auto | none | #rrggbb: 1-px outline round the finished stack "
                         "(auto uses the sheet's stored outline if any)")
    ap.add_argument("--no-shadow", action="store_true", help="no drop shadow in preview/gif/viewer")
    ap.add_argument("--bg", default="#e9e5dd", help="background of preview/gif/viewer")
    ap.add_argument("--dirs", type=int, default=0, help="write an N-direction sheet (8, 16, 32 ...)")
    ap.add_argument("--normals", action="store_true", help="write a matching 3D normal-map slice strip (NAME_normals.png)")
    ap.add_argument("--emissive", action="store_true", help="write a matching auto-emissive mask slice strip (NAME_emissive.png)")
    ap.add_argument("--gif", action="store_true", help="write a turntable GIF")
    ap.add_argument("--gif-angle", type=float, metavar="DEG",
                    help="write a fixed-camera GIF at --fps (max 50), clockwise degrees from front. Add --gif for both GIFs")
    ap.add_argument("--viewer", action="store_true", help=argparse.SUPPRESS)   # default now; kept for old commands
    ap.add_argument("--no-viewer", action="store_true", help="skip the drag-to-turn HTML viewer")
    ap.add_argument("--vox", action="store_true", help="write a MagicaVoxel .vox")
    ap.add_argument("--no-obj", action="store_true", help="skip the .obj/.mtl/_palette.png next to the .glb")
    ap.add_argument("--height", type=float, help="mesh height in metres, e.g. 1.6 for a person "
                                                 "(default: 16 art pixels per metre)")
    ap.add_argument("--ppm", type=float, default=16, help="art pixels per metre in the mesh (16); "
                                                          "keep one value across a set of props")
    ap.add_argument("--all", action="store_true", help="--dirs 16 --gif --vox")
    ap.add_argument("--scale", type=int, default=0, help="preview/gif pixel scale (auto: preview about 1600 px wide)")
    a = ap.parse_args()

    for key in ("count", "slice_width", "frames"):
        value = getattr(a, key)
        if value is not None and value <= 0:
            fail(f"--{key.replace('_', '-')} must be positive")
    if a.count and a.slice_width:
        fail("choose either --count or --slice-width")
    if any(v is not None and not math.isfinite(v) for v in (a.squash, a.spacing, a.height, a.ppm, a.fps, a.gif_angle)):
        fail("camera, scale and frame rate must be finite")
    # Browsers can stretch a 10 ms GIF frame to 100 ms. Keep every delay >= 20 ms.
    if a.gif_angle is not None and not 100 / 65535 <= a.fps <= 50:
        fail("--gif-angle needs --fps at most 50 and frame delays of 2 to 65535 centiseconds.")
    if not os.path.isfile(a.sheet):
        fail(f"no such file: {a.sheet}")
    im = Image.open(a.sheet)
    meta = {k: int(im.info[k]) for k in ("slices", "frames") if str(im.info.get(k, "")).isdigit()}
    stored_outline = str(im.info.get("outline", "")).strip()
    if stored_outline and not (stored_outline.startswith("#") and len(stored_outline) == 7):
        stored_outline = ""
    sheet = np.array(im.convert("RGBA"))
    sh_, sw = sheet.shape[:2]
    if (a.height is not None and a.height <= 0) or a.ppm <= 0:
        fail("--height and --ppm must be positive")
    if a.squash <= 0 or a.squash > 1.0:
        fail("--squash must be in (0, 1]")
    if a.spacing < 0:
        fail("--spacing must be non-negative")
    if a.fps <= 0:
        fail("--fps must be positive")
    if a.dirs < 0 or a.scale < 0:
        fail("--dirs and --scale must be non-negative")
    if a.count and meta.get("slices") and a.count != meta["slices"]:
        fail(f"--count {a.count} disagrees with the sheet, which says it holds {meta['slices']} slices "
             "(stored by save_sheet); drop --count or fix it")
    if a.frames and meta.get("frames") and a.frames != meta["frames"]:
        fail(f"--frames {a.frames} disagrees with the sheet, which says it holds {meta['frames']} frames "
             "(stored by save_sheet); drop --frames or fix it")
    a.count = a.count or (None if a.slice_width else meta.get("slices"))
    a.frames = a.frames or meta.get("frames") or 1
    if a.count:
        if sw % a.count:
            fail(f"sheet is {sw} px wide, not divisible by --count {a.count}")
        W = sw // a.count
    elif a.slice_width:
        if sw % a.slice_width:
            fail(f"sheet is {sw} px wide, not divisible by --slice-width {a.slice_width}")
        W = a.slice_width
    else:
        fail(f"--count N (slices in the row) or --slice-width W is required; the sheet is {sw}x{sh_} px")
    if a.slice_width and meta.get("slices") and sw // W != meta["slices"]:
        fail(f"--slice-width {W} disagrees with the sheet, which stores {meta['slices']} slices")
    F = max(1, a.frames)
    if sh_ % F:
        fail(f"sheet is {sh_} px tall, not divisible by --frames {F}")
    H, D = sw // W, sh_ // F
    alpha = sheet[..., 3].copy()
    sheet[..., 3] = np.where(alpha >= 128, 255, 0)
    sheet[sheet[..., 3] == 0] = 0
    vols = [np.stack([sheet[f * D:(f + 1) * D, z * W:(z + 1) * W] for z in range(H)]) for f in range(F)]
    vol = vols[0]
    if a.all:
        a.dirs, a.gif, a.vox = a.dirs or 16, True, True
    if a.outline == "auto":
        outline_str = stored_outline or "none"
    elif a.outline in ("none", "", None):
        outline_str = "none"
    else:
        outline_str = a.outline if a.outline.startswith("#") else "#" + a.outline
    outline = None if outline_str == "none" else hexrgb(outline_str)
    bg = hexrgb(a.bg)
    shadow = not a.no_shadow

    name = a.name or os.path.splitext(os.path.basename(a.sheet))[0].removesuffix("_slices")
    out = a.out or os.path.dirname(os.path.abspath(a.sheet))
    os.makedirs(out, exist_ok=True)
    f = lambda s: os.path.join(out, name + s)
    files = {}

    # preview: labelled turns on top, then bottom row with flat views, exploded stack, and 1:1 light/dark swatches
    shown = min(F, 12)
    missed = set()
    preview_img, fk, (cw, ch) = build_preview(vols, a.squash, a.spacing, outline, shadow, bg, a.scale,
                                              missed=missed)
    preview_img.save(f("_preview.png"))
    files["preview"] = os.path.abspath(f("_preview.png"))

    rep = {"sheet": os.path.abspath(a.sheet), "slices": H, "slice_size": [W, D], "size_WxDxH": [W, D, H],
           "voxels": int((vol[..., 3] > 0).sum()),
           "render": {"squash": a.squash, "spacing": a.spacing, "outline": outline_str},
           "preview_layout": ("rows 1-2: labelled turns 0,45,...,315 deg clockwise (0 = front toward the camera); "
                              f"bottom row: flat front, side (front to the left), back, top (at {fk}x), exploded stack, "
                              "and 1:1 light/dark delivery swatches" if F == 1 else
                              f"one row per frame (first {shown} of {F}): labelled turns 0,45,...,315 deg clockwise "
                              "(0 = front toward the camera); bottom row: flat front, side (front to the left), "
                              f"back, top of frame 0 (at {fk}x), exploded stack, and 1:1 light/dark delivery swatches")}
    if F > 1:
        rep["frames"] = F

    if F == 1 and rep["voxels"]:
        from glb import write_glb, write_obj
        from voxlib import trim
        mesh_h, mesh_d, mesh_w = trim(vol).shape[:3]
        ppm = mesh_h / a.height if a.height else a.ppm
        write_glb(f(".glb"), vol, ppm)
        files["glb"] = os.path.abspath(f(".glb"))
        if not a.no_obj:
            files["obj"] = [os.path.abspath(p) for p in write_obj(f(".obj"), vol, ppm)]
        rep["mesh_size_m"] = [round(v / ppm, 3) for v in (mesh_w, mesh_d, mesh_h)]
        rep["mesh_size_order"] = ["width", "depth", "height"]
        rep["pixels_per_metre"] = round(ppm, 3)

    if a.dirs:
        # cells[i]: facing i; one cell per animation frame
        cells = [[render(v, i * 360 / a.dirs - 90, a.squash, a.spacing, outline, missed=missed) for v in vols]
                 for i in range(a.dirs)]                # facing: clockwise from +x (right) on screen
        fh_, fw_ = cells[0][0].shape[:2]
        if F == 1:
            per = min(a.dirs, 8)
            rows = math.ceil(a.dirs / per)
            spot = lambda i, k: ((i // per), (i % per))
        else:
            per, rows = F, a.dirs
            spot = lambda i, k: (i, k)
        grid = np.zeros((rows * fh_, per * fw_, 4), np.uint8)
        for i in range(a.dirs):
            for k, fr in enumerate(cells[i]):
                r, c = spot(i, k)
                grid[r * fh_:(r + 1) * fh_, c * fw_:(c + 1) * fw_] = fr
        Image.fromarray(grid).save(f(f"_dirs{a.dirs}.png"))
        files["dirs"] = os.path.abspath(f(f"_dirs{a.dirs}.png"))
        rep["dirs"] = {"count": a.dirs, "frame_size": [fw_, fh_], "per_row": per,
                       "facing": "facing i points i*360/N deg clockwise from right; "
                                 "i = round(atan2(vy, vx) / (2*pi) * N) mod N (screen y down)",
                       "layout": f"cell i ({per} per row) is facing i" if F == 1 else
                                 "row i is facing i; column k is animation frame k"}
    gifs = []
    if a.gif:
        gifs.append(("gif", "_turntable.gif", None))
    if a.gif_angle is not None:
        gifs.append(("animation_gif" if a.gif else "gif", "_animation.gif", a.gif_angle))
    for key, suffix, angle in gifs:
        kg = a.scale or max(1, min(8, 420 // max(cw, ch)))
        path = f(suffix)
        write_gif(path, vols, a.fps, angle, kg, bg, a.squash, a.spacing, outline, shadow, missed)
        files[key] = os.path.abspath(path)
    if not a.no_viewer:
        tpl = os.path.join(HERE, "..", "assets", "viewer.html")
        if not os.path.isfile(tpl):
            fail(f"viewer template missing: {tpl}")
        buf = io.BytesIO()
        Image.fromarray(sheet).save(buf, "PNG")
        cfg = {"name": name, "count": H, "frames": F, "fps": a.fps,
               "squash": a.squash, "spacing": a.spacing, "bg": "#%02x%02x%02x" % bg,
               "outline": outline_str if outline else None, "shadow": shadow,
               "src": "data:image/png;base64," + base64.b64encode(buf.getvalue()).decode()}
        with open(tpl, encoding="utf-8") as template:
            html = template.read().replace("/*CONFIG*/null", json.dumps(cfg).replace("<", r"\u003c"), 1)
        with open(f("_viewer.html"), "w", encoding="utf-8") as fh:
            fh.write(html)
        files["viewer"] = os.path.abspath(f("_viewer.html"))
    if a.normals:
        _save_strip([compute_normals(v) for v in vols], f("_normals.png"))
        files["normals"] = os.path.abspath(f("_normals.png"))
    if a.emissive:
        _save_strip([detect_emissive(v) for v in vols], f("_emissive.png"))
        files["emissive"] = os.path.abspath(f("_emissive.png"))
    if a.vox:
        names = [f(".vox")] if F == 1 else [f(f"_f{k}.vox") for k in range(F)]
        if all(write_vox(p, v) for p, v in zip(names, vols)):
            files["vox"] = os.path.abspath(names[0]) if F == 1 else [os.path.abspath(p) for p in names]
        else:
            rep.setdefault("notes", []).append(".vox skipped: MagicaVoxel models are at most 256 per side")

    rep["files"] = files
    rep["warnings"] = all_warnings(vols, alpha)
    if missed:
        rep["missed_slices"] = sorted(missed)
        rep["warnings"].append("Some occupied slices disappear completely at sampled render angles. "
                               "Check missed_slices, increase --squash or thicken those parts for 2D use.")
    print(json.dumps(rep, indent=1))


if __name__ == "__main__":
    main()
