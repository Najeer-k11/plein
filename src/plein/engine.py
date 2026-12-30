"""The canvas: layers of paint, and the few ways paint gets onto them.
Units: the canvas is always 1000 wide; the height follows from its shape."""
import numpy as np
from PIL import Image, ImageDraw
from scipy import ndimage
from .brushes import BRUSHES, noise, tip


def rgb(c):
    c = c.lstrip("#")
    if len(c) == 3:
        c = "".join(x * 2 for x in c)
    return np.array([int(c[i:i + 2], 16) for i in (0, 2, 4)], np.float32) / 255


def curve(pts, step):
    """A smooth line through the points, as rows of x, y, pressure."""
    p = np.array([[q[0], q[1], q[2] if len(q) > 2 else 1.0] for q in pts], float)
    if len(p) == 1:
        return p
    if len(p) > 2:
        e = np.vstack([2 * p[0] - p[1], p, 2 * p[-1] - p[-2]])
        t = np.linspace(0, 1, 17)[:-1, None]
        out = []
        for a, b, c, d in zip(e, e[1:], e[2:], e[3:]):
            out.append(.5 * (2 * b + (c - a) * t + (2 * a - 5 * b + 4 * c - d) * t ** 2
                             + (3 * b - a - 3 * c + d) * t ** 3))
        p = np.vstack(out + [p[-1:]])
    L = np.concatenate([[0], np.cumsum(np.hypot(*np.diff(p[:, :2], axis=0).T))])
    n = max(2, int(L[-1] / step) + 1)
    s = np.linspace(0, L[-1], n)
    return np.stack([np.interp(s, L, p[:, i]) for i in range(3)], 1)


def roughen(pts, amount, rng, detail=5.0, closed=True, keep=None):
    """Breaks straight edges into rocky ones. `keep(a, b)` spares an edge."""
    p = [np.array(q[:2], float) for q in pts]
    pairs = list(zip(p, p[1:] + p[:1])) if closed else list(zip(p, p[1:]))
    out = []

    def split(a, b, depth):
        L = np.hypot(*(b - a))
        if L < detail or depth > 9:
            return [a]
        t = rng.uniform(.35, .65)
        nrm = np.array([a[1] - b[1], b[0] - a[0]]) / L
        m = a + (b - a) * t + nrm * rng.normal(0, .5) * amount * min(L, 120) * .28
        return split(a, m, depth + 1) + split(m, b, depth + 1)

    for a, b in pairs:
        out += [a] if keep and keep(a, b) else split(a, b, 0)
    return out if closed else out + [p[-1]]


class Canvas:
    def __init__(self, width, height, layers):
        self.w, self.h, self.s = width, height, width / 1000
        self.H = height / self.s
        self.order = list(layers)
        self.paint = {}
        n = np.random.default_rng(7)
        g = ndimage.zoom(n.normal(0, 1, (400, 400)), 1.6, order=1)      # canvas grain
        g = ndimage.gaussian_filter(g, .5); g /= g.std() * 2.2
        k = max(1.0, self.s * .8)
        g = ndimage.zoom(g, k, order=1).astype(np.float32) if k > 1.01 else g.astype(np.float32)
        self.grain = np.tile(g, (height // g.shape[0] + 1, width // g.shape[1] + 1))[:height, :width]

    def layer(self, name):
        if name not in self.order:
            self.order.append(name)
        if name not in self.paint:
            self.paint[name] = (np.zeros((self.h, self.w, 3), np.float32),
                                np.zeros((self.h, self.w), np.float32))
        return self.paint[name]

    def put(self, layer, box, mask, color, inside=False):
        """Lays colour through a mask. inside=True paints only on paint."""
        if box is None:
            return
        x0, y0, x1, y1 = box
        c, a = self.layer(layer)
        c, a = c[y0:y1, x0:x1], a[y0:y1, x0:x1]
        color = np.asarray(color, np.float32)
        if inside:
            c += (color - c) * (mask * (a > 0))[..., None]
            return
        out = mask + a * (1 - mask)
        k = np.divide(mask, out, out=np.zeros_like(mask), where=out > 1e-4)
        c += (color - c) * k[..., None]
        a[:] = out

    def polygon(self, pts):
        """Coverage of a polygon: its box in pixels and a mask."""
        q = np.array([p[:2] for p in pts], float) * self.s
        x0, y0 = np.floor(q.min(0)).astype(int) - 1
        x1, y1 = np.ceil(q.max(0)).astype(int) + 2
        x0, y0, x1, y1 = max(0, x0), max(0, y0), min(self.w, x1), min(self.h, y1)
        if x1 <= x0 or y1 <= y0:
            return None, None
        im = Image.new("L", ((x1 - x0) * 3, (y1 - y0) * 3))
        ImageDraw.Draw(im).polygon([tuple(v) for v in (q - (x0, y0)) * 3], fill=255)
        im = im.resize((x1 - x0, y1 - y0), Image.BOX)
        return (x0, y0, x1, y1), np.asarray(im, np.float32) / 255

    def stroke(self, layer, pts, brush, size, color, rng, opacity=1.0, taper=(.0, .0),
               dry=None, inside=False, mask=None, angle=None):
        b = BRUSHES[brush]
        px = max(1.2, size * self.s)
        path = curve(pts, max((.35 if px > 12 else .9) / self.s, size * b["spacing"]))
        n = len(path)
        pad = int(px * .75) + 3
        lo = np.floor(path[:, :2].min(0) * self.s).astype(int) - pad
        hi = np.ceil(path[:, :2].max(0) * self.s).astype(int) + pad
        x0, y0, x1, y1 = max(0, lo[0]), max(0, lo[1]), min(self.w, hi[0]), min(self.h, hi[1])
        if x1 <= x0 or y1 <= y0:
            return
        buf = np.zeros((y1 - y0, x1 - x0), np.float32)
        load = np.zeros_like(buf) if px > 5 and brush not in ("soft", "round", "liner") else None
        grain = self.grain[y0:y1, x0:x1] * b["grain"]
        variant = int(rng.integers(5))
        dry = b["dry"] if dry is None else dry
        d = np.gradient(path[:, :2], axis=0) if n > 1 else np.array([[1.0, 0.0]])
        turn = np.rad2deg(np.unwrap(np.arctan2(d[:, 1], d[:, 0])))
        spin = b.get("spin", 0)
        for i, (x, y, press) in enumerate(path):
            t = i / max(1, n - 1)
            k = press
            if taper[0] and t < taper[0]:
                k *= .12 + .88 * (t / taper[0]) ** .7
            if taper[1] and t > 1 - taper[1]:
                k *= .12 + .88 * ((1 - t) / taper[1]) ** .7
            a = angle if angle is not None else turn[i] if b["follow"] else b.get("tilt", 0)
            if spin:
                a += rng.uniform(-spin, spin)
            r = max(1.2, px * k)
            r = round(r * 2) / 2 if r < 24 else float(round(r / 2) * 2)
            h = tip(brush, variant, r, int(round(a / 4) * 4) % 360)
            s = h.shape[0]
            u, v = int(round(x * self.s - s / 2)) - x0, int(round(y * self.s - s / 2)) - y0
            u0, v0, u1, v1 = max(0, u), max(0, v), min(buf.shape[1], u + s), min(buf.shape[0], v + s)
            if u1 <= u0 or v1 <= v0:
                continue
            h = h[v0 - v:v1 - v, u0 - u:u1 - u]
            if brush == "soft":
                m = h
            else:
                m = np.clip((h + grain[v0:v1, u0:u1] - dry * (.15 + .95 * t ** 1.4)) / max(b["soft"], min(.7, 4.5 / r)), 0, 1)
            tgt = buf[v0:v1, u0:u1]
            np.maximum(tgt, m, out=tgt)
            if load is not None:
                w = load[v0:v1, u0:u1]
                np.maximum(w, h - .3 * t, out=w)
        if load is not None:                 # bristles leave lighter and darker lines
            k = np.clip(load - .85, -.7, .6) * b.get("ridge", .16)
            color = np.clip(np.asarray(color, np.float32) * (1 + k[..., None]), 0, 1)
        buf *= opacity
        if mask is not None:
            buf *= mask[y0:y1, x0:x1]
        self.put(layer, (x0, y0, x1, y1), buf, color, inside)

    def smear(self, layer, pts, size, strength, rng):
        """Drags wet paint along a line."""
        c, a = self.layer(layer)
        px = max(4, int(size * self.s))
        path = curve(pts, max(1 / self.s, size * .06))
        m = np.clip(tip("chunk", int(rng.integers(5)), float(px), 0) * 3, 0, 1) * strength
        s = m.shape[0]; held = None
        for x, y, _ in path:
            u, v = int(x * self.s - s / 2), int(y * self.s - s / 2)
            if u < 0 or v < 0 or u + s > self.w or v + s > self.h:
                held = None
                continue
            cc, aa = c[v:v + s, u:u + s], a[v:v + s, u:u + s]
            now = np.dstack([cc * aa[..., None], aa])
            if held is not None:
                now = now + (held - now) * m[..., None]
                aa[:] = now[..., 3]
                cc[:] = np.where(aa[..., None] > 1e-3, now[..., :3] / np.maximum(aa, 1e-3)[..., None], cc)
            held = now

    def image(self, paper="#e9e4da"):
        out = np.empty((self.h, self.w, 3), np.float32); out[:] = rgb(paper)
        for name in self.order:
            if name in self.paint:
                c, a = self.paint[name]
                out += (c - out) * a[..., None]
        return Image.fromarray((np.clip(out, 0, 1) * 255 + .5).astype(np.uint8))
