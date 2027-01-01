"""What an agent can paint. Every operation is one JSON object."""
import functools
import json
import os

import numpy as np
from .brushes import BRUSHES, noise
from .engine import Canvas, curve, rgb, roughen
from .head import HAIR
from .moods import MOODS

OPS = {}
COMMON = {"op", "layer", "inside", "note", "seed"}


class PaintError(ValueError):
    pass


def op(name, need, may, doc):
    def add(f):
        OPS[name] = dict(run=f, need=need.split(), may=may.split(), doc=doc)
        return f
    return add


class Painter:
    def __init__(self, doc, width=None):
        w, h = doc["size"]
        width = width or w
        self.doc = doc
        self.c = Canvas(width, max(1, round(width * h / w)), doc.get("layers", []))
        self.tick = lambda: None                # called inside long operations, for films
        self.pal = {**MOODS[doc.get("mood", "day")], **doc.get("palette", {})}

    def color(self, spec, rng=None, jitter=0.0):
        """'grass', '#8f9a48', 'grass+mist:0.3' (30% mist; more can follow), or a list to pick from."""
        if isinstance(spec, list):
            spec = spec[int(rng.integers(len(spec)))]
        base, *mixes = str(spec).split("+")
        c = self._one(base)
        for mix in mixes:
            other, _, k = mix.partition(":")
            try:
                c = c + (self._one(other) - c) * float(k or .5)
            except ValueError as e:
                raise e if isinstance(e, PaintError) else PaintError(f"'{spec}': write a mix as name+other:0.3") from None
        if jitter and rng is not None:
            c = np.clip(c * (1 + rng.normal(0, jitter)) + rng.normal(0, jitter * .25, 3), 0, 1)
        return c

    def _one(self, s):
        s = s.strip()
        if s in self.pal:
            s = self.pal[s]
        try:
            return rgb(s)
        except (ValueError, IndexError):
            raise PaintError(f"unknown colour '{s}'. Use #rrggbb or one of: {', '.join(self.pal)}") from None

    def run(self, i, o):
        d = OPS[o["op"]]
        rng = np.random.default_rng([self.doc.get("seed", 1), o.get("seed", i)])
        d["run"](self, o, rng, o.get("layer", "main"), bool(o.get("inside", False)))

    def region(self, pts):
        """A full-size mask of a polygon."""
        box, m = self.c.polygon(pts)
        full = np.zeros((self.c.h, self.c.w), np.float32)
        if box:
            full[box[1]:box[3], box[0]:box[2]] = m
        return full


def check(doc):
    """Every problem in a painting, in words an agent can act on."""
    bad = []
    s = doc.get("size")
    if not (isinstance(s, list) and len(s) == 2 and all(isinstance(v, int) and 16 <= v <= 8000 for v in s)):
        bad.append("size must be [width, height] in pixels, 16 to 8000")
    if doc.get("mood", "day") not in MOODS:
        bad.append(f"unknown mood '{doc['mood']}'. Moods: {', '.join(MOODS)}")
    if not isinstance(doc.get("ops", []), list):
        return bad + ["ops must be a list"]
    for i, o in enumerate(doc.get("ops", [])):
        at = f"op {i}"
        if not isinstance(o, dict) or o.get("op") not in OPS:
            bad.append(f"{at}: unknown op {o.get('op') if isinstance(o, dict) else o!r}. Ops: {', '.join(OPS)}")
            continue
        d = OPS[o["op"]]; at += f" ({o['op']})"
        bad += [f"{at}: needs '{k}'" for k in d["need"] if k not in o]
        bad += [f"{at}: doesn't know '{k}'. It takes: {', '.join(d['need'] + d['may'])}"
                for k in o if k not in COMMON and k not in d["need"] and k not in d["may"]]
        if o.get("brush", "chunk") not in BRUSHES:
            bad.append(f"{at}: unknown brush '{o['brush']}'. Brushes: {', '.join(BRUSHES)}")
        if o["op"] == "study" and isinstance(o.get("image"), str) and not os.path.isfile(o["image"]):
            bad.append(f"{at}: no such picture: {o['image']}. Give the path of a local file")
        if o["op"] == "portrait" and o.get("hair", "long") not in HAIR:
            bad.append(f"{at}: unknown hair '{o['hair']}'. Hair: {', '.join(HAIR)}. Its colour is `hair_color`")
        if o.get("surface", "grass") not in SURFACES:
            bad.append(f"{at}: unknown surface '{o['surface']}'. Surfaces: {', '.join(SURFACES)}")
        if o["op"] == "cliff" and o.get("side") not in ("left", "right"):
            bad.append(f"{at}: 'side' must be left or right")
        for k in ("at",):
            if k in o and not (isinstance(o[k], list) and len(o[k]) == 2 and all(isinstance(n, (int, float)) for n in o[k])):
                bad.append(f"{at}: '{k}' must be [x, y]")
        for k in ("width", "base", "height", "horizon", "top", "bottom", "reach", "haze", "scale", "size", "length", "drop", "jag", "glow"):
            if k in o and (isinstance(o[k], bool) or not isinstance(o[k], (int, float))):
                bad.append(f"{at}: '{k}' must be a number")
        for k in ("turn", "tilt", "nod", "smile", "age", "face", "beard", "light", "gaze", "detail", "loose"):
            if o["op"] in ("portrait", "study") and k in o and not (isinstance(o[k], (int, float)) and -1 <= o[k] <= 1):
                bad.append(f"{at}: '{k}' must be a number from -1 to 1")
        for k in ("points", "region", "flow"):
            v = o.get(k)
            if v is not None and not (isinstance(v, list) and len(v) >= (3 if k == "region" else 1) and all(
                    isinstance(p, list) and len(p) in (2, 3) and all(isinstance(n, (int, float)) for n in p) for p in v)):
                bad.append(f"{at}: '{k}' must be a list of [x, y] points" + (", at least 3" if k == "region" else ""))
    return bad


def render(doc, width=None, upto=None, each=None):
    bad = check(doc)
    if bad:
        raise PaintError("\n".join(bad))
    p = Painter(doc, width)
    for i, o in enumerate(doc["ops"][:upto]):
        p.tick = (lambda i=i, o=o: each(i, o, p)) if each else (lambda: None)
        try:
            p.run(i, o)
        except PaintError:
            raise
        except Exception as e:
            raise PaintError(f"op {i} ({o['op']}): {type(e).__name__}: {e}") from e
        if each:
            each(i, o, p)
    return p


# ---------------------------------------------------------------- flat paint

@op("gradient", "colors", "from to",
    "Fills the layer from top to bottom with 2 or more colours, between heights `from` and `to`.")
def gradient(p, o, rng, layer, inside):
    c = p.c
    cols = np.array([p.color(x) for x in o["colors"]])
    y0, y1 = o.get("from", 0), o.get("to", c.H)
    y = np.arange(c.h) / c.s
    t = np.clip((y - y0) / max(1e-6, y1 - y0), 0, 1) * (len(cols) - 1)
    g = np.stack([np.interp(t, np.arange(len(cols)), cols[:, k]) for k in range(3)], 1)
    img = np.repeat(g[:, None], c.w, 1).astype(np.float32)
    img += c.grain[..., None] * .008
    c.put(layer, (0, 0, c.w, c.h), np.ones((c.h, c.w), np.float32), img, inside)


@op("shape", "points color", "rough smooth opacity fade edge",
    "A flat silhouette: block in with this. `rough` 0-1 breaks the outline into rock, `smooth` rounds it into hills. "
    "`fade`: [colour, y0, y1] blends toward a colour going down (mist at the foot of a mountain). "
    "`edge`: size of brush marks along the outline, 0 for a clean cut.")
def shape(p, o, rng, layer, inside):
    c, pts = p.c, o["points"]
    if o.get("smooth"):
        pts = curve(pts + [pts[0]], 4)[:, :2].tolist()
    if o.get("rough"):
        M = 2
        off = lambda q: q[0] <= M or q[0] >= 1000 - M or q[1] >= c.H - M
        pts = roughen(pts, o["rough"], rng, keep=lambda a, b: off(a) and off(b))
    box, m = c.polygon(pts)
    if box is None:
        return
    col = np.broadcast_to(p.color(o["color"], rng), (m.shape[0], m.shape[1], 3)).copy()
    if o.get("fade"):
        f, y0, y1 = o["fade"]
        y = (np.arange(box[1], box[3]) / c.s - y0) / max(1e-6, y1 - y0)
        t = np.clip(y, 0, 1)[:, None, None] ** 1.3
        col += (p.color(f) - col) * t
    c.put(layer, box, m * o.get("opacity", 1), col.astype(np.float32), inside)
    e = o.get("edge", 0)
    if e and not o.get("fade"):
        q = np.array([v[:2] for v in pts], float)
        if not o.get("rough"):               # even steps along plain edges
            q = np.vstack([np.linspace(a, b, max(2, int(np.hypot(*(b - a)) / 6)), endpoint=False) for a, b in zip(q, np.roll(q, -1, 0))])
        i = 0
        while i < len(q) - 2:
            j = min(len(q) - 1, i + int(rng.integers(8, 22)))
            seg = q[i:j + 1]
            if (seg[:, 0] > 3).any() and (seg[:, 0] < 997).any() and (seg[:, 1] < c.H - 3).any():
                c.stroke(layer, seg[[0, len(seg) // 2, -1]].tolist(), "chunk", e, p.color(o["color"], rng), rng,
                         taper=(.3, .6), dry=.7, inside=inside)
            i = j


# ---------------------------------------------------------------- brush work

@op("stroke", "points color", "brush size opacity taper dry angle region jitter",
    "One brush stroke through the points, each [x, y] or [x, y, pressure 0-1]. `taper`: [start, end] as shares of "
    "the stroke. `dry` 0-1: how much paint runs out by the end. `region`: stay inside this polygon.")
def stroke(p, o, rng, layer, inside):
    p.c.stroke(layer, o["points"], o.get("brush", "chunk"), o.get("size", 30), p.color(o["color"], rng, o.get("jitter", 0)),
               rng, o.get("opacity", 1), tuple(o.get("taper", (.1, .3))), o.get("dry"), inside,
               p.region(o["region"]) if o.get("region") else None, o.get("angle"))


def contains(q, x, y):
    """Which points lie in a polygon."""
    a, b = q, np.roll(q, -1, 0)
    r = np.zeros(len(x), bool)
    for (x0, y0), (x1, y1) in zip(a, b):
        if y0 != y1:
            r ^= ((y0 > y) != (y1 > y)) & (x < (x1 - x0) * (y - y0) / (y1 - y0) + x0)
    return r


@op("hatch", "region colors", "brush size length angle flow cover opacity jitter wander bend dry taper lock thin perspective",
    "Many strokes that fill a region: the workhorse for grass, rock faces and fields. Direction: `angle` in degrees "
    "(0 right, 90 down) or `flow`, a line the strokes run along. `cover` 0.2 scattered to 3 solid. `lock`: true cuts "
    "strokes off at the region's edge; false lets them overshoot, which looks painted. `thin`: [x0,y0,x1,y1] fewer "
    "strokes toward the second point. `perspective`: [y0, y1] strokes grow from tiny at y0 to full size at y1.")
def hatch(p, o, rng, layer, inside):
    c = p.c
    q = np.array([v[:2] for v in o["region"]], float)
    size, length = o.get("size", 24), o.get("length", 90)
    persp = o.get("perspective")
    lo, hi = np.maximum(q.min(0), (-40, -40)), np.minimum(q.max(0), (1040, c.H + 40))
    if (hi <= lo).any():
        return
    pts = rng.uniform(lo, hi, (24000, 2))
    pts = pts[contains(q, pts[:, 0], pts[:, 1])]
    if not len(pts):
        return
    area = np.prod(hi - lo) * len(pts) / 24000
    k = lambda y: np.clip((y - persp[0]) / (persp[1] - persp[0]), .07, 1.3) if persp else np.ones_like(y)
    if o.get("thin"):
        a, b = np.array(o["thin"][:2], float), np.array(o["thin"][2:], float)
        t = ((pts - a) @ (b - a)) / max(1e-6, (b - a) @ (b - a))
        pts = pts[rng.uniform(0, 1, len(pts)) > np.clip(t, 0, 1)]
    if persp:                                # small strokes need more of them
        w = 1 / k(pts[:, 1]) ** 1.3; mean = w.mean()
        if len(pts):
            pts = pts[rng.choice(len(pts), len(pts), p=w / w.sum())]
        area *= mean
    n = min(len(pts), int(o.get("cover", 1) * area / (size * length * .55)) + 1, 6000)
    pts = pts[:n]
    if persp:
        pts = pts[np.argsort(pts[:, 1])]
    flow = curve(o["flow"], 6) if o.get("flow") else None
    fd = np.gradient(flow[:, :2], axis=0) if flow is not None else None
    mask = p.region(o["region"]) if o.get("lock") else None
    base, wander, bend = np.deg2rad(o.get("angle", 0)), np.deg2rad(o.get("wander", 8)), o.get("bend", .08)
    for x, y in pts:
        a = base
        if flow is not None:
            j = np.argmin((flow[:, 0] - x) ** 2 + (flow[:, 1] - y) ** 2)
            a = np.arctan2(fd[j, 1], fd[j, 0])
        a += rng.normal(0, 1) * wander
        z = float(k(y))
        L, s = length * z * rng.uniform(.55, 1.35), size * max(z, .14) * rng.uniform(.6, 1.3)
        d = np.array([np.cos(a), np.sin(a)]); m = np.array([x, y])
        b = np.array([-d[1], d[0]]) * L * rng.normal(0, bend)
        c.stroke(layer, [m - d * L / 2, m + b, m + d * L / 2], o.get("brush", "chunk"), s,
                 p.color(o["colors"], rng, o.get("jitter", .03)), rng, o.get("opacity", 1),
                 tuple(o.get("taper", (.15, .45))), o.get("dry"), inside, mask)


@op("smear", "points", "size strength",
    "Drags the paint already on the layer along a line: streaks in a sky, soft edges, reflections.")
def smear(p, o, rng, layer, inside):
    p.c.smear(layer, o["points"], o.get("size", 40), o.get("strength", .8), rng)


@op("mist", "at size color", "opacity flat broken",
    "Soft air at a point. `flat` stretches it sideways. `broken` 0-1 tears it up with noise. Between layers it makes depth.")
def mist(p, o, rng, layer, inside):
    c = p.c
    x, y = o["at"]; rx = o["size"] * o.get("flat", 2.5); ry = o["size"]
    X = (np.arange(c.w) / c.s - x) / rx; Y = (np.arange(c.h) / c.s - y) / ry
    m = np.exp(-2.2 * (X[None] ** 2 + Y[:, None] ** 2)).astype(np.float32)
    b = o.get("broken", .3)
    if b:
        n = noise((c.h, c.w), (c.H / max(8, ry * .35), 1000 / max(8, ry * .9)), rng)
        m *= np.clip(1 + b * 1.6 * n, 0, 1.4).astype(np.float32)
    c.put(layer, (0, 0, c.w, c.h), np.clip(m * o.get("opacity", .5), 0, 1), p.color(o["color"]), inside)


# ---------------------------------------------------------------- subjects

@op("clouds", "at width", "height light shade amount sun",
    "A heap of cloud whose flat bottom is centred at `at`. `sun` is -1 lit from the left to 1 from the right. "
    "`amount` 0.3 wisps to 1.5 dense.")
def clouds(p, o, rng, layer, inside):
    c = p.c
    x, y = o["at"]; w = o["width"]; h = o.get("height", w * .42); sun = o.get("sun", -.5)
    light, shade, am = o.get("light", "cloud"), o.get("shade", "cloud_shade"), o.get("amount", 1)
    A, B = p.color(shade), p.color(light)
    tone = lambda k, jit: np.clip((A + (B - A) * k) * (1 + rng.normal(0, jit)) + rng.normal(0, jit * .25, 3), 0, 1)
    heads = [(rng.uniform(-.42, .42), rng.uniform(.45, 1), rng.uniform(.14, .3)) for _ in range(5)]
    top = lambda u: max([hh * np.exp(-((u - q) / s) ** 2) for q, hh, s in heads] + [.12]) * (1 - abs(2 * u) ** 4)

    def puff(u, v, s, col, op, long=1.0):
        a = rng.uniform(-.7, .4)
        d = np.array([np.cos(a), np.sin(a)]) * s * rng.uniform(.3, .9) * long
        m = np.array([x + u * w, y - v * h])
        c.stroke(layer, [m - d, m + rng.normal(0, s * .15, 2), m + d], "cloud" if rng.random() < .55 else "dry", s,
                 col, rng, op, (.25, .5), .45, inside)

    unit = max(h * .36, w * .13)
    many = max(1, w / h / 2.4)
    for _ in range(int(30 * am * many)):
        u = rng.uniform(-.5, .5); v = rng.uniform(0, .9) * top(u)
        puff(u, v, unit * rng.uniform(.7, 1.3), tone(.35, .012), .4, 1.3)
    for _ in range(int(52 * am * many)):
        u = rng.uniform(-.48, .48); t = rng.uniform(0, 1) ** .6
        k = np.clip(.2 + .8 * t + sun * u * .5, 0, 1)
        puff(u, top(u) * t, unit * rng.uniform(.3, .9), tone(.35 + .65 * k, .01), .4 + .5 * k)
    for _ in range(int(14 * am * many)):       # torn edges and wisps
        u = rng.uniform(-.66, .66)
        puff(u, rng.uniform(-.05, .9) * top(u * .75), unit * rng.uniform(.15, .35), p.color(light), .6, 3)


@op("bushes", "points", "size colors light lumps",
    "Bushes growing along a line. `light`: a colour touched onto their tops, or leave it out for silhouettes.")
def bushes(p, o, rng, layer, inside):
    c = p.c; size = o.get("size", 40)
    line = curve(o["points"], size * .22)
    cols = o.get("colors", ["bush", "bush+near:.35"])
    for x, y, k in line:
        for _ in range(o.get("lumps", 2)):
            s = size * k * rng.uniform(.45, 1.05)
            m = np.array([x + rng.normal(0, size * .15), y - rng.uniform(0, .45) * size * k])
            c.stroke(layer, [m, m + rng.normal(0, s * .2, 2)], "leaf", s, p.color(cols, rng, .05), rng, 1, (0, 0), 0, inside)
            c.stroke(layer, [m - (0, s * .05), m + (0, s * .12)], "chunk", s * .62, p.color(cols, rng, .03), rng, 1, (0, 0), 0, inside)
    if o.get("light"):
        for x, y, k in line[::2]:
            s = size * k * rng.uniform(.2, .4)
            m = np.array([x + rng.normal(0, size * .2), y - size * k * rng.uniform(.35, .75)])
            c.stroke(layer, [m, m + (s * .4, -s * .1)], "leaf", s, p.color(o["light"], rng, .05), rng, .75, (0, 0), .2, inside)


@op("tree", "at height", "kind color light lean",
    "One tree standing at `at`. `kind`: pine or round.")
def tree(p, o, rng, layer, inside):
    c = p.c; x, y = o["at"]; h = o["height"]; col = o.get("color", "bush"); lean = o.get("lean", 0) * h
    c.stroke(layer, [[x, y, 1], [x + lean, y - h, .35]], "liner", h * .045, p.color(col), rng, 1, (0, .3), 0, inside)
    if o.get("kind", "pine") == "pine":
        t = .12
        while t < 1:
            s = h * .23 * (1 - t) ** .85 + h * .006
            m = np.array([x + lean * t, y - h * t])
            for side in (-1, 1):
                e = m + (side * s * rng.uniform(.75, 1.2), s * rng.uniform(.25, .5))
                c.stroke(layer, [m, (m + e) / 2 + (0, -s * .05), e], "chunk", max(1.5, h * .07 * (1.2 - t)), p.color(col, rng, .05), rng, 1, (0, .6), .3, inside)
                if o.get("light") and side == 1:
                    c.stroke(layer, [m + (0, -s * .1), e + (0, -s * .15)], "dry", max(1.2, h * .03), p.color(o["light"], rng, .05), rng, .7, (.1, .5), .5, inside)
            t += .05
    else:
        for i in range(26):
            r, a = np.sqrt(rng.uniform()) * h * .28, rng.uniform(0, 2 * np.pi)
            m = np.array([x + lean + r * np.cos(a), y - h * .68 + r * np.sin(a) * .85])
            up = o.get("light") and i > 12 and np.sin(a) < .1
            c.stroke(layer, [m, m + (h * .02, 0)], "leaf", h * rng.uniform(.14, .26) * (.7 if up else 1),
                     p.color(o["light"] if up else col, rng, .05), rng, 1, (0, 0), 0, inside)


@op("waterfall", "at drop", "width color strands opacity",
    "Water falling from `at` for `drop`, fading into spray at the foot.")
def waterfall(p, o, rng, layer, inside):
    c = p.c; x, y = o["at"]; d = o["drop"]; w = o.get("width", 14); col = p.color(o.get("color", "water"))
    op_ = o.get("opacity", .8)
    n = o.get("strands", 4)
    for i in range(n):
        u = x + (i / max(1, n - 1) - .5) * w + rng.normal(0, w * .07)
        L = d * rng.uniform(.65, 1)
        for part, k in ((1, .4), (.7, .5), (.4, .7)):
            c.stroke(layer, [[u, y + rng.uniform(0, d * .02), .8], [u, y + L * part, 1]], "liner",
                     max(1.1, w * rng.uniform(.08, .24)), col, rng, op_ * k, (0, .5), .1, inside)
    for _ in range(8):
        m = (x + rng.normal(0, w * .9), y + d * rng.uniform(.82, 1.0))
        c.stroke(layer, [m, (m[0] + w * .5, m[1])], "soft", w * rng.uniform(1.2, 2.6), col, rng, op_ * .16, (0, 0), 0, inside)


@op("stream", "points", "width color glint",
    "A water trail seen from above the ground, drawn from far to near: it widens on its way. Zigzag the points, "
    "close together far away and wide apart nearby.")
def stream(p, o, rng, layer, inside):
    c = p.c; w = o.get("width", 14); col = o.get("color", "water+mist:.35")
    q = curve(o["points"], 3)
    n = len(q); t = np.linspace(0, 1, n)
    d = np.gradient(q[:, :2], axis=0); d /= np.maximum(np.hypot(*d.T), 1e-6)[:, None]
    wob = np.interp(t, np.linspace(0, 1, max(4, n // 9)), rng.uniform(.45, 1.35, max(4, n // 9)))
    half = w / 2 * (.08 + .92 * t ** 1.5) * wob * (1.15 - .55 * np.abs(d[:, 0]))   # flat reaches look thinner
    side = np.stack([-d[:, 1], d[:, 0]], 1)
    for a in range(0, n - 1, 6):               # short pieces: bends stay clean
        b = min(n, a + 8)
        l = q[a:b, :2] + side[a:b] * half[a:b, None]; r = q[a:b, :2] - side[a:b] * half[a:b, None]
        box, m = c.polygon(np.vstack([l, r[::-1]]))
        if box:
            c.put(layer, box, m, p.color(col), inside)
    for _ in range(int(n / 9)):
        i = int(rng.integers(max(1, n - 8))); j = min(n - 1, i + int(rng.integers(4, 14)))
        c.stroke(layer, q[[i, (i + j) // 2, j], :2].tolist(), "dry", max(1.2, half[i] * 1.1),
                 p.color(o.get("glint", "cloud")), rng, .8, (.3, .5), .5, inside)


@op("lightning", "points", "width color core glow forks jag",
    "A bolt along the points: a wide glow, a coloured edge and a white-hot core. `width` of the core at its start (5), it thins to the end. "
    "`forks`: how many side branches (3). `jag` 0-1 how crooked (0.5). `glow` 0-1 (0.5). For electric arcs use small widths. Paint it on a layer above what it lights.")
def lightning(p, o, rng, layer, inside):
    c = p.c; w = o.get("width", 5); jag = o.get("jag", .5); glow = o.get("glow", .5)
    col, core = p.color(o.get("color", "#ffc14d")), p.color(o.get("core", "#fffbe8"))
    main = np.array(roughen(o["points"], 1.5 * jag, rng, detail=max(5, w * 1.6), closed=False))
    bolts = [(main, w)]
    for _ in range(o.get("forks", 3)):
        i = int(rng.integers(len(main) // 8, max(len(main) // 8 + 1, len(main) * 3 // 4)))
        d = main[min(len(main) - 1, i + 4)] - main[max(0, i - 4)]
        a = np.arctan2(d[1], d[0]) + rng.choice([-1, 1]) * rng.uniform(.4, .9)
        L = np.hypot(*np.ptp(main, axis=0)) * rng.uniform(.10, .28)
        e = main[i] + np.array([np.cos(a), np.sin(a)]) * L
        bolts.append((np.array(roughen([main[i], e], 2.2 * jag, rng, detail=max(4, w), closed=False)), w * .42))

    def line(q, size, color, op_, brush):
        n = len(q)                            # straight pieces, so that the corners stay sharp
        for i in range(n - 1):
            k = 1 - .65 * i / max(1, n - 1)
            c.stroke(layer, [q[i], q[i + 1]], brush, max(.8, size * k), color, rng, op_, (0, 0), 0, inside)

    if glow:
        for q, z in bolts:
            t = q[::max(1, len(q) // 14)]
            c.stroke(layer, [*t, q[-1]], "soft", z * 11, col, rng, .42 * glow, (0, .2), 0, inside)
            c.stroke(layer, [*t, q[-1]], "soft", z * 4.5, col, rng, .75 * glow, (0, .2), 0, inside)
    for q, z in bolts:
        line(q, z * 1.9, col, .9, "round")
    for q, z in bolts:
        line(q, z, core, 1, "round")


@op("birds", "at", "spread count size color",
    "A small flock.")
def birds(p, o, rng, layer, inside):
    x, y = o["at"]; w = o.get("spread", 70); col = p.color(o.get("color", "cloud"))
    for _ in range(o.get("count", 14)):
        s = o.get("size", 6) * rng.uniform(.5, 1.1)
        bx, by = x + rng.normal(0, w * .5), y + rng.normal(0, w * .14)
        l, r, f = rng.uniform(.2, .8), rng.uniform(.2, .8), rng.uniform(-.2, .2)
        p.c.stroke(layer, [[bx - s, by - s * l, .3], [bx, by, 1], [bx + s, by - s * r + s * f, .3]], "round",
                   max(.9, s * .28), col, rng, .95, (0, 0), 0, inside)


@op("figure", "at height", "color dark facing",
    "A traveller in a cloak, standing at `at`. Small and in the accent colour, it gives the scene its scale.")
def figure(p, o, rng, layer, inside):
    c = p.c; x, y = o["at"]; h = o["height"]; f = o.get("facing", 1)
    dark, col = p.color(o.get("dark", "near")), p.color(o.get("color", "accent"))
    P = lambda *q: [[x + a * h * f, y - b * h] for a, b in q]
    for a in (-.06, .07):
        c.stroke(layer, P((a, .3), (a * 1.2, 0)), "round", h * .075, dark, rng)
    for pts, k in ((P((-.09, .84), (.08, .84), (.17, .5), (.24, .2), (.1, .16), (-.05, .2), (-.2, .17), (-.15, .5)), col),
                   (P((-.09, .84), (-.02, .84), (-.05, .5), (-.09, .19), (-.2, .17), (-.15, .5)), col * .72)):
        box, m = c.polygon(pts)
        if box:
            c.put(layer, box, m, k, inside)
    c.stroke(layer, P((0, .9), (0, .91)), "round", h * .15, dark, rng)


# ---------------------------------------------------------------- whole pieces of land

SURFACES = ("grass", "snow", "sand")


def surface(p, kind):
    """The palette with its grass turned to snow or sand."""
    if kind == "grass":
        return p.pal
    c = lambda s: "#" + "".join(f"{round(float(v) * 255):02x}" for v in p.color(s))
    if kind == "snow":
        return {**p.pal, "grass_light": c("cloud"), "grass": c("cloud+cloud_shade:.4"), "grass_dark": c("cloud_shade+mist:.2"), "shade": c("cloud_shade+mid:.4")}
    d = MOODS["desert"]
    return {**p.pal, **{k: d[k] for k in ("grass_light", "grass", "grass_dark", "shade")}}


def piece(p, o, rng, layer, build):
    from .scenes import Scene
    s = Scene(p.doc["size"], p.doc.get("mood", "day"), int(rng.integers(1 << 30)))
    s.flip = False
    build(s)
    before = p.pal; p.pal = surface(p, o.get("surface", "grass"))
    try:
        for i, x in enumerate(s.ops):
            OPS[x["op"]]["run"](p, x, np.random.default_rng([int(rng.integers(1 << 30)), i]), layer, bool(x.get("inside")))
    finally:
        p.pal = before


@op("mountain", "at width base", "haze surface sun",
    "A whole mountain with brushed rock and a lit face: `at` its summit, `width` at the foot, `base` the height of its foot. "
    "`haze` 0-0.6 pales it with distance. `surface`: snow (default), grass or sand on the lit face. `sun`: 1 lit from the right (default, like slope and hill), -1 from the left.")
def mountain(p, o, rng, layer, inside):
    def build(s):
        x, y = o["at"]; w = o["width"] / 2
        s.flip = o.get("sun", 1) > 0
        s.mountain(layer, 1000 - x if s.flip else x, y, w, w, o["base"], o.get("haze", 0))
    piece(p, {"surface": "snow", **o}, rng, layer, build)


@op("range", "base height", "falls surface",
    "A far mountain range across the whole canvas, `height` tall, standing on `base`, with mist at its foot. `falls`: true adds waterfalls.")
def range_(p, o, rng, layer, inside):
    piece(p, o, rng, layer, lambda s: s.range(o["base"], o["height"], bool(o.get("falls", False))))


@op("slope", "at width base", "haze surface sun",
    "A rock cliff with a sunlit meadow sweeping down its back: `at` its top, `width`, `base` the height of its foot. The meadow "
    "falls to the right, `sun` 1, or to the left with `sun` -1. `haze` 0-0.6 for distance. `surface`: grass (default), snow, sand.")
def slope(p, o, rng, layer, inside):
    w = o["width"] / 1.8 * (-1 if o.get("sun", 1) < 0 else 1)
    piece(p, o, rng, layer, lambda s: s.slope(layer, o["at"][0] - .35 * w, w, o["at"][1], o["base"], o.get("haze", 0)))


@op("cliff", "side top base", "reach bottom surface",
    "A dark rock wall at the `side` left or right, that frames the picture. `top` and `base` are heights, `reach` how far it comes in (300), "
    "`bottom` how far down its grassy foot goes.")
def cliff(p, o, rng, layer, inside):
    def build(s):
        s.flip = o["side"] == "left"
        s.cliff(o["base"], o["top"], o.get("reach", 300), o.get("bottom", o["base"] + .3 * (o["base"] - o["top"])))
    piece(p, o, rng, layer, build)


@op("ground", "horizon", "surface",
    "A flat valley floor from `horizon` to the bottom: long strokes, bands of cloud shadow and sun, a few stones and woods far away.")
def ground(p, o, rng, layer, inside):
    piece(p, o, rng, layer, lambda s: s.field(o["horizon"]))


@op("hill", "points", "haze surface scale",
    "Rolling ground filling everything below its crest line `points` (left to right, edge to edge), lit on one flank of each rise. "
    "Use 3 or 4, back to front, each on its own layer. `haze` 0.5 far to 0 near; `scale` 0.45 far to 1.3 near.")
def hill(p, o, rng, layer, inside):
    q = curve(sorted(o["points"]), 6)
    x, y = np.maximum.accumulate(q[:, 0]), q[:, 1]
    prof = lambda v: float(np.interp(v, x, y))
    v = [prof(i) for i in range(0, 1001, 20)]
    tops = [i * 20 for i in range(1, 50) if v[i] <= v[i - 1] and v[i] < v[i + 1]] or [300, 750]
    piece(p, o, rng, layer, lambda s: s.hill(layer, prof, tops[:5], o.get("haze", 0), o.get("scale", 1)))


@op("ledge", "top", "surface",
    "The ground at our feet: a rocky ledge from `top` to the bottom of the canvas with lit tufts, and dark bushes along the lower edge. It closes the picture.")
def ledge(p, o, rng, layer, inside):
    piece(p, o, rng, layer, lambda s: s.ledge(o["top"], figures=False))


# ---------------------------------------------------------------- people, and painting from pictures

TICKS = 40                                    # frames that one of these fills in a film


def paint_plan(p, layer, inside, strokes, mask, seed):
    from scipy import ndimage
    from .study import lay
    c = p.c
    zoom = np.clip(np.stack(np.meshgrid((np.arange(c.h) + .5) * mask.shape[0] / c.h - .5, (np.arange(c.w) + .5) * mask.shape[1] / c.w - .5, indexing="ij")), 0, None)
    full = ndimage.map_coordinates(ndimage.gaussian_filter(mask, .8), zoom, order=1, mode="nearest")
    edge = np.clip((full - .38 + c.grain * .10) * 4, 0, 1).astype(np.float32)      # a brushed edge, not a cut one
    c.put(layer, (0, 0, c.w, c.h), edge, np.mean([s[2] for s in strokes[:60]], 0), inside)
    every = max(1, -(-len(strokes) // TICKS))
    for i, (pts, k, color, brush, op_) in enumerate(strokes):
        c.stroke(layer, pts, brush, k, color, np.random.default_rng([seed, i]), op_, (.12, .25), .25, inside, edge)
        if i % every == every - 1:
            p.tick()


@functools.lru_cache(4)
def study_plan(key, stamp):
    from .study import plan, reference
    o = json.loads(key)
    ref, mask = reference(o["image"], o["box"], o["H"])
    n = 3 + round(2 * o["detail"])
    big = min(o["box"][2] - o["box"][0], o["box"][3] - o["box"][1]) * .09
    sizes = [big / 2 ** (i * 4 / (n - 1) * (.55 + .45 * o["detail"])) for i in range(n)]
    return plan(ref, mask, sizes, np.random.default_rng(o["seed"]), o["detail"], o["focus"], loose=o["loose"]), mask


@op("study", "image", "box focus detail loose",
    "Paints from a reference picture (a local file): large brushes first, small ones where they are needed. The way to "
    "copy an old master or to paint from a photo. `box` [x0,y0,x1,y1]: where it goes, by default the whole canvas; it is "
    "cropped to fit. `focus`: [[x,y,radius], ...] gets the finest work: always put it on faces and hands. "
    "`detail` 0-1 (0.6), `loose` 0-1 (0.5) freer strokes.")
def study(p, o, rng, layer, inside):
    seed = int(rng.integers(1 << 30))
    key = json.dumps({"image": o["image"], "box": o.get("box") or [0, 0, 1000, 1000 * p.doc["size"][1] / p.doc["size"][0]], "H": round(1000 * p.doc["size"][1] / p.doc["size"][0], 3),
                      "detail": max(0, o.get("detail", .6)), "loose": max(0, o.get("loose", .5)), "focus": o.get("focus", []), "seed": seed})
    strokes, mask = study_plan(key, os.path.getmtime(o["image"]))
    paint_plan(p, layer, inside, strokes, mask, seed)


@functools.lru_cache(4)
def portrait_plan(key):
    from .head import picture
    from .study import WORK, plan
    o = json.loads(key); s = WORK / 1000
    x, y = o["at"]; h = o["height"]
    ref, mask = picture(WORK, max(1, round(o["H"] * s)), x * s, y * s, h * s, o, {k: np.array(v, np.float32) for k, v in o["col"].items()})
    n = 4 + round(o["detail"])
    sizes = [h * f for f in (.17, .085, .042, .021, .0115)[:n]]
    cx, cy = x + h * .10 * o["turn"], y + h * .60
    focus = [[cx, cy, h * .34], [cx, y + h * .52, h * .2]]
    return plan(ref, mask, sizes, np.random.default_rng(o["seed"]), .55 + .4 * o["detail"], focus, loose=o["loose"]), mask


@op("portrait", "at height", "turn tilt nod hair hair_color skin eyes lips smile age face beard clothes trim light gaze detail loose",
    "An invented person, head and shoulders, painted with brushes. `at` is the top of the head, `height` the size of the head "
    "from crown to chin (about 380 on an upright canvas); the shoulders reach about 1.9 heights below `at`. `turn` -1 to the left, 1 to the "
    "right, 0.4 is a classic pose; `tilt` the head sideways; `nod` down. `hair`: long, bun, short, bald. `smile`, `age`, `beard` 0-1; `face` "
    "-1 narrow to 1 broad. `light` -1 from the left, 1 from the right. `gaze` 1 looks at us, 0 straight ahead. Colours: "
    "skin, hair_color, eyes, lips, clothes, trim. Paint the background on a layer behind it first. It has no hands.")
def portrait(p, o, rng, layer, inside):
    seed = int(rng.integers(1 << 30))
    skin = p.color(o.get("skin", "#c98f6d"))
    col = {"skin": skin, "hair": p.color(o.get("hair_color", "#4a2c1c")), "eyes": p.color(o.get("eyes", "#5a3d25")),
           "lips": p.color(o["lips"]) if "lips" in o else np.clip(skin * np.array([.86, .52, .54]), 0, 1), "cloth": p.color(o.get("clothes", "near")), "trim": p.color(o.get("trim", o.get("clothes", "near")))}
    d = dict(turn=.4, tilt=0, nod=0, hair="long", smile=.3, age=0, face=0, beard=0, light=-1, gaze=1, detail=.8, loose=.5)
    key = json.dumps({**{k: o.get(k, v) for k, v in d.items()}, "at": o["at"], "height": o["height"], "H": 1000 * p.doc["size"][1] / p.doc["size"][0],
                      "col": {k: [round(float(q), 4) for q in v] for k, v in col.items()}, "seed": seed})
    strokes, mask = portrait_plan(key)
    if strokes:
        paint_plan(p, layer, inside, strokes, mask, seed)
