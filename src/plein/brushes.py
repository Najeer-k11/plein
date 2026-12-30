"""Brush tips. A tip is a height map: where it is high, paint reaches the
canvas first. As a stroke runs dry only the high bristles still touch, which
is what makes the streaks and the ragged ends."""
import functools
import numpy as np
from scipy import ndimage

N = 192

# aspect: length along the stroke / width across it.  follow: turns with the
# stroke.  tilt: fixed angle when it doesn't.  spacing: share of the size.
BRUSHES = {
    "chunk":  dict(aspect=.75, follow=True,  spacing=.05, grain=.18, dry=.62, soft=.07,
                   use="The main brush: ragged and streaky. Grass, slopes, ground, blocking in."),
    "dry":    dict(aspect=.45, follow=True,  spacing=.05, grain=.30, dry=.80, soft=.09,
                   use="Nearly out of paint, separate bristles. Light raking over rock or a field."),
    "flat":   dict(aspect=.22, follow=False, spacing=.04, grain=.10, dry=.35, soft=.06, tilt=-18,
                   use="A flat edge held at one angle. Rock planes, cliffs, snow."),
    "round":  dict(aspect=1.0, follow=False, spacing=.06, grain=0.0, dry=0.0, soft=.05,
                   use="Hard and round. Clean blocking in, figures."),
    "cloud":  dict(aspect=.80, follow=False, spacing=.16, grain=.12, dry=.30, soft=.16, spin=180,
                   use="Broken, turning blob. Clouds, spray, foam."),
    "leaf":   dict(aspect=1.0, follow=False, spacing=.22, grain=0.0, dry=.10, soft=.10, spin=180,
                   use="A cluster of small leaves. Bushes, trees, distant woods."),
    "liner":  dict(aspect=1.0, follow=False, spacing=.12, grain=.05, dry=.15, soft=.20,
                   use="Thin and tapering. Water trails, waterfalls, branches, cracks."),
    "soft":   dict(aspect=1.0, follow=False, spacing=.10, grain=0.0, dry=0.0, soft=1.0,
                   use="Airbrush. Mist, glow, depth. Use a low opacity."),
}


def noise(shape, cells, rng):
    """Smooth noise from -1 to 1; cells = how many bumps in y and x."""
    cy, cx = (max(2, int(c)) for c in cells)
    g = rng.uniform(-1, 1, (cy + 3, cx + 3))
    y = np.linspace(1, cy + 1, shape[0]); x = np.linspace(1, cx + 1, shape[1])
    return ndimage.map_coordinates(g, np.meshgrid(y, x, indexing="ij"), order=3, mode="nearest")


@functools.lru_cache(None)
def height(name, variant=0):
    rng = np.random.default_rng([sorted(BRUSHES).index(name), variant])
    ax = np.linspace(-1.15, 1.15, N)
    y, x = np.meshgrid(ax, ax, indexing="ij")
    x = x / BRUSHES[name]["aspect"]
    n = lambda a, b=None: noise((N, N), (a, b or a), rng)
    if name == "soft":
        r2 = x * x + y * y
        return np.clip(np.exp(-3.2 * r2) - np.exp(-3.2), 0, 1) / (1 - np.exp(-3.2))
    if name == "round":
        return (1 - np.hypot(x, y)) * 3
    if name == "liner":
        return (1 - np.hypot(x, y)) * 1.6
    if name == "leaf":
        h = np.full((N, N), -1.0)
        for _ in range(26):
            r, t = np.sqrt(rng.uniform(0, 1)) * .85, rng.uniform(0, 2 * np.pi)
            a, L = rng.uniform(0, np.pi), rng.uniform(.13, .26)
            dx, dy = x - r * np.cos(t), y - r * np.sin(t)
            u, v = dx * np.cos(a) + dy * np.sin(a), dy * np.cos(a) - dx * np.sin(a)
            h = np.maximum(h, 1 - np.hypot(u / L, v / (L * .5)))
        return h
    if name == "flat":
        r = np.maximum(np.abs(x) ** 4, np.abs(y) ** 6)
        return 1 - r + .30 * n(26, 2) + .25 * n(9, 3) + .15 * n(30)
    if name == "dry":
        r = np.hypot(x, y) ** 3
        return .75 - r + .55 * n(44, 2) + .35 * n(12, 2) + .25 * n(24)
    if name == "cloud":
        h = np.full((N, N), -1.0)
        for _ in range(7):
            cx, cy, r = rng.uniform(-.5, .5), rng.uniform(-.5, .5), rng.uniform(.3, .6)
            h = np.maximum(h, 1 - (np.hypot(x - cx, y - cy) / r) ** 2)
        return h * .8 + .1 + .35 * n(8) + .25 * n(22)
    # chunk
    r = np.hypot(x + .22 * n(5), y + .16 * n(5)) ** 3
    return .82 - r + .52 * n(38, 2) + .34 * n(11, 3) + .24 * n(26)


@functools.lru_cache(None)
def blurred(name, variant, level):
    return ndimage.gaussian_filter(height(name, variant), .6 * 2 ** (level / 2))


@functools.lru_cache(4096)
def tip(name, variant, px, angle):
    """The height map at a size in pixels, turned by whole degrees."""
    d = max(3, int(np.ceil(px * 1.15)) + 2)
    if name != "soft" and BRUSHES[name]["aspect"] < 1 and abs(angle) % 180:
        d = int(d * 1.1)
    c = (d - 1) / 2
    y, x = np.mgrid[0:d, 0:d] - c
    a = np.deg2rad(angle)
    k = (N - 1) / 2.3 * 2 / px
    u = (x * np.cos(a) + y * np.sin(a)) * k + (N - 1) / 2
    v = (y * np.cos(a) - x * np.sin(a)) * k + (N - 1) / 2
    if k > 1.5:                              # small tips: no aliasing
        h = blurred(name, variant, int(round(2 * np.log2(k * .4 / .6))))
    else:
        h = height(name, variant)
    low = 0.0 if name == "soft" else -9.0
    return ndimage.map_coordinates(h, [v, u], order=1, cval=low).astype(np.float32)
