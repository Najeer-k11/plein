"""Painting from a picture, the way a copyist does: large brushes first, then
smaller ones only where the canvas still differs from what is seen."""
import functools
import os

import numpy as np
from PIL import Image, ImageOps
from scipy import ndimage

from .engine import Canvas

WORK = 640                                    # the plan is made at one size, so every size paints alike


def tensor(lum, sigma):
    """Which way the forms run at each point, as an angle, and how clearly."""
    gx, gy = ndimage.sobel(lum, 1), ndimage.sobel(lum, 0)
    f = lambda a: ndimage.gaussian_filter(a, sigma)
    a, b, c = f(gx * gx), f(gy * gy), f(gx * gy)
    return .5 * np.arctan2(2 * c, a - b) + np.pi / 2, np.sqrt((a - b) ** 2 + 4 * c * c) / (a + b + 1e-4)


def plan(ref, mask, sizes, rng, accuracy=.5, focus=(), limit=16000, loose=.5):
    """Strokes that rebuild `ref` (h, w, 3 at WORK wide). Yields (points, size, colour, brush)."""
    h, w = ref.shape[:2]
    s = w / 1000
    c = Canvas(w, h, ["m"])
    under = ref[mask > .5].mean(0) if (mask > .5).any() else np.zeros(3)
    col, a = c.layer("m"); col[:] = under; a[:] = 1
    lum = ref @ np.array([.3, .59, .11], np.float32)
    yy, xx = np.mgrid[0:h, 0:w]
    care = np.zeros((h, w), np.float32)
    for fx, fy, fr in focus:
        care = np.maximum(care, np.exp(-(((xx / s - fx) ** 2 + (yy / s - fy) ** 2) / fr ** 2) ** 2))
    out = []
    for n, size in enumerate(sizes):
        px = size * s
        fine = n / max(1, len(sizes) - 1)
        # colours average over the stroke, but never across the edge of the subject
        sg = max(.35, px * .22)
        wgt = ndimage.gaussian_filter(mask, sg) + 1e-4
        seen = np.stack([ndimage.gaussian_filter(ref[..., k] * mask, sg) / wgt for k in range(3)], 2)
        ang, sure = tensor(lum, max(1.2, px * .5))
        step = max(2, int(round(px * .5)))
        allow = (.022 + .09 * (1 - accuracy)) * (1 - .62 * care) * (1 if n else 0)
        if fine > .7 and len(focus):          # smallest brushes: mostly where it matters
            allow = allow * (1 + 1.5 * (1 - care))
        for sweep in range(2 if n else 1):
            err = np.abs(c.layer("m")[0] - seen).mean(2) * (mask > .5) - allow
            H, W = -(-h // step), -(-w // step)
            pad = np.full((H * step, W * step), -1.0, np.float32); pad[:h, :w] = np.where(mask > .5, err, -1)
            cells = pad.reshape(H, step, W, step).transpose(0, 2, 1, 3).reshape(H * W, -1)
            best = cells.argmax(1); worst = cells.max(1); mean = np.maximum(cells, 0).mean(1)
            hit = np.flatnonzero((worst > -1 if n == 0 else mean > .003))
            hit = hit[np.argsort(-mean[hit])][:max(0, limit - len(out))]
            rng.shuffle(hit)
            for i in hit:
                y = (i // W) * step + best[i] // step; x = (i % W) * step + best[i] % step
                color = seen[y, x]
                pts = [(x, y)]
                hop = max(1.0, px * .45); longest = int(4 + 7 * (1 - fine) + 3 * loose)
                a0 = ang[y, x] if sure[y, x] > .3 else rng.normal(0, .35)      # nothing to follow: calm, level strokes
                for sign in (1, -1):
                    d = np.array([np.cos(a0), np.sin(a0)]) * sign; p = np.array([x, y], float); side = []
                    for _ in range(longest // 2):
                        q = p + d * hop
                        u, v = int(round(q[0])), int(round(q[1]))
                        if not (0 <= u < w and 0 <= v < h) or mask[v, u] < .5:
                            break
                        if np.abs(seen[v, u] - color).mean() > (.035 + .05 * loose) * (1.6 - fine):
                            break
                        side.append(tuple(q)); p = q
                        e = np.array([np.cos(ang[v, u]), np.sin(ang[v, u])])
                        if e @ d < 0:
                            e = -e
                        d = d * .45 + e * .55 * sure[v, u] + d * .55 * (1 - sure[v, u]); d /= np.hypot(*d) + 1e-9
                    pts = pts + side if sign == 1 else side[::-1] + pts
                pts = [[round((a + .5) / s, 2), round((b + .5) / s, 2)] for a, b in pts]
                k = size * rng.uniform(.8, 1.2)
                tint = np.clip(color + rng.normal(0, .012 * loose, 3) * (1 - fine), 0, 1)
                brush = "round" if px < 2.4 else ("chunk", "chunk", "dry")[int(rng.integers(3))]
                if len(pts) == 1:
                    pts.append([pts[0][0] + size * .3, pts[0][1]])
                st = (pts, k, tint.astype(np.float32), brush, .92 if fine < .6 else .85)
                lay(c, "m", st, np.random.default_rng(len(out)), True)
                out.append(st)
    return out


def lay(c, layer, st, rng, inside):
    pts, k, color, brush, opacity = st
    c.stroke(layer, pts, brush, k, color, rng, opacity, (.12, .25), .25, inside)


@functools.lru_cache(4)
def read(path, stamp):
    with Image.open(path) as im:
        im = ImageOps.exif_transpose(im)
        if im.mode in ("RGBA", "LA", "P"):
            im = im.convert("RGBA"); bg = Image.new("RGBA", im.size, "white"); im = Image.alpha_composite(bg, im)
        im = im.convert("RGB")
        im.thumbnail((2400, 2400), Image.LANCZOS)
        return im


def reference(path, box, H):
    """The picture, cropped to fill `box`, on a canvas of WORK pixels width; and where it lies."""
    im = read(path, os.path.getmtime(path))
    x0, y0, x1, y1 = box
    s = WORK / 1000
    w, h = max(1, round((x1 - x0) * s)), max(1, round((y1 - y0) * s))
    im = ImageOps.fit(im, (w, h), Image.LANCZOS)
    ch = max(1, round(H * s))
    ref = np.zeros((ch, WORK, 3), np.float32); mask = np.zeros((ch, WORK), np.float32)
    X, Y = round(x0 * s), round(y0 * s)
    a = np.asarray(im, np.float32) / 255
    u0, v0, u1, v1 = max(0, X), max(0, Y), min(WORK, X + w), min(ch, Y + h)
    if u1 > u0 and v1 > v0:
        ref[v0:v1, u0:u1] = a[v0 - Y:v1 - Y, u0 - X:u1 - X]; mask[v0:v1, u0:u1] = 1
    return ref, mask
