"""An invented person: a head and shoulders built in space, turned, lit from one
side, and handed on as a picture and a mask for the brushes to paint."""
import numpy as np
from scipy import ndimage

HAIR = ("long", "bun", "short", "bald")
SKIN, HAIRM, CLOTH, EYE = 0, 1, 2, 3


def smin(a, b, k):
    h = np.maximum(k - np.abs(a - b), 0) / k
    return np.minimum(a, b) - h * h * k * .25


def smax(a, b, k):
    return -smin(-a, -b, k)


def ell(p, c, r):
    q = (p - np.array(c, np.float32)) / np.array(r, np.float32)
    k0 = np.sqrt((q * q).sum(-1)); q /= np.array(r, np.float32)
    k1 = np.sqrt((q * q).sum(-1)) + 1e-6
    return k0 * (k0 - 1) / k1


def cap(p, a, b, ra, rb):
    a, b = np.array(a, np.float32), np.array(b, np.float32)
    t = np.clip(((p - a) @ (b - a)) / ((b - a) @ (b - a)), 0, 1)
    return np.sqrt(((p - a - t[..., None] * (b - a)) ** 2).sum(-1)) - (ra + (rb - ra) * t)


def rot(yaw, pitch, roll):
    cy, sy, cp, sp, cr, sr = np.cos(yaw), np.sin(yaw), np.cos(pitch), np.sin(pitch), np.cos(roll), np.sin(roll)
    Y = np.array([[cy, 0, sy], [0, 1, 0], [-sy, 0, cy]]); X = np.array([[1, 0, 0], [0, cp, -sp], [0, sp, cp]])
    return (np.array([[cr, -sr, 0], [sr, cr, 0], [0, 0, 1]]) @ Y @ X).astype(np.float32)


NECK = np.array([0, -.62, -.22], np.float32)


class Head:
    def __init__(self, turn, tilt, nod, hair, smile, age, face, beard):
        self.R = rot(turn * .95, -nod * .35, tilt * .35); self.B = rot(turn * .45, 0, 0)
        self.hair, self.smile, self.w, self.jaw = hair, smile, 1 + .10 * face, face
        self.age, self.beard = age, beard

    def local(self, p, R):                    # turned about the neck
        return (p - NECK) @ R + NECK

    def flesh(self, q):
        m = q.copy(); m[..., 0] = np.abs(m[..., 0]) / self.w
        d = ell(m, (0, .30, -.14), (.70, .74, .80))
        d = smin(d, ell(m, (0, -.26, .12), (.53, .62, .56)), .22)
        d = smin(d, ell(m, (0, -.80, .43), (.15 + .05 * max(0, self.jaw), .12, .13)), .22)
        d = smin(d, ell(m, (.31, -.17, .41), (.19, .17, .18)), .26)                          # cheeks
        d = smin(d, ell(m, (.17, .225, .575), (.17, .05, .09)), .20)                         # brow
        d = smax(d, -ell(m, (.275, .07, .82), (.16, .10, .20)), .20)                        # sockets
        d = smin(d, ell(m, (0, -.47, .53), (.25, .19, .19)), .16)                            # muzzle
        lift = self.smile * .9 * m[..., 0] ** 2
        l = m.copy(); l[..., 1] -= lift
        d = smin(d, ell(l, (.055, -.440, .705), (.115, .036, .045)), .035)                   # lips
        d = smin(d, ell(l, (0, -.515, .700), (.125, .042, .055)), .045)
        line = np.sqrt((l[..., 1] + .474 - .010 * np.cos(m[..., 0] * 28)) ** 2 + (l[..., 2] - .765 + .9 * m[..., 0] ** 2) ** 2)
        d = smax(d, -np.where(m[..., 0] < .20, line - .012, 1.0), .02)
        d = smin(d, cap(m, (0, .14, .665), (0, -.20, .835), .052, .072), .085)               # nose
        d = smin(d, ell(m, (0, -.225, .835), (.074, .064, .07)), .04)
        d = smin(d, ell(m, (.080, -.240, .750), (.050, .046, .075)), .06)
        d = smax(d, -ell(m, (.046, -.292, .800), (.026, .018, .035)), .02)
        # lids: a thin shell over the eye, open in the middle
        e = m - np.array([.272, .052, .555], np.float32)
        ball = np.sqrt((e ** 2).sum(-1))
        lens = e[..., 1] - (.052 - 2.3 * (e[..., 0] + .012) ** 2 - .010 * self.smile), -(e[..., 1] + .044 - 1.7 * e[..., 0] ** 2)
        gap = np.maximum(*lens)                                                              # below 0 = open
        lid = smax(ball - .162, -gap - .004, .012)
        d = smin(d, lid, .035)
        d = smax(d, -np.maximum(ball - .30, np.maximum(gap, .10 - e[..., 2])), .012)
        d = smin(d, ell(m, (.695, -.03, -.12), (.055, .19, .12)), .05)                       # ears
        return d

    def eye(self, q):
        m = q.copy(); m[..., 0] = np.abs(m[..., 0]) / self.w
        return np.sqrt(((m - np.array([.272, .052, .555], np.float32)) ** 2).sum(-1)) - .146

    def hairs(self, q):
        if self.hair == "bald":
            return np.full(q.shape[:-1], 9.0, np.float32)
        m = q.copy(); part = q[..., 0] + .10; m[..., 0] = np.abs(m[..., 0]) / self.w
        d = ell(m, (0, .36, -.20), (.80, .80, .86))
        d = smax(d, -(np.abs(part) * .6 + np.abs(q[..., 1] - 1.16) * .5 - .0 + .012), .05) if self.hair != "short" else d
        if self.hair == "short":
            d = smin(d, ell(q, (.10, .86, .22), (.56, .28, .46)), .15)
            d = smax(d, -ell(m, (0, -.12, .72), (.66, .74, .72)), .05)
            return smax(d, -(q[..., 1] + .12 + .5 * np.maximum(q[..., 2] + .1, 0)), .08)
        d = smax(d, -ell(m, (0, -.04, .74), (.56, .80, .70)), .06)                           # the face opening
        if self.hair == "bun":
            d = smax(d, -(q[..., 1] + .32 + .2 * q[..., 2]), .08)
            return smin(d, ell(q, (0, .84, -.78), (.36, .34, .34)), .08)
        wave = .022 * np.sin(q[..., 1] * 9 + q[..., 0] * 3)
        m[..., 0] += wave
        d = smin(d, cap(m, (.60, .34, -.06), (.64, -.55, -.02), .21, .20), .20)
        d = smin(d, cap(m, (.64, -.55, -.02), (.56, -1.40, .22), .20, .10), .10)
        return smin(d, ell(q, (0, -.45, -.52), (.72, .95, .36)), .12)

    def body(self, p):
        q = self.local(p, self.B); m = q.copy(); m[..., 0] = np.abs(m[..., 0])
        low = m.copy(); low[..., 1] = np.maximum(m[..., 1], -2.45)      # runs on down, out of the picture
        d = ell(low, (0, -2.45, -.30), (1.02, 1.05, .58))
        d = smin(d, cap(m, (.30, -1.42, -.34), (1.10, -1.72, -.34), .19, .32), .30)
        return smin(d, cap(m, (1.10, -1.72, -.34), (1.42, -3.6, -.10), .32, .34), .22)

    def parts(self, p):
        q = self.local(p, self.R)
        flesh = self.flesh(q)
        neck = cap(p, (0, -.45, -.24), (0, -1.55, -.36), .32, .37)
        torso = self.body(p)
        skin = smin(smin(flesh, neck, .12), torso, .16)
        return skin, self.hairs(q), torso - .035, self.eye(q)

    def neckline(self, p):
        q = self.local(p, self.B)
        return q[..., 1] + 1.72 - 1.0 * np.abs(q[..., 0]) ** 1.7 - np.clip((.0 - q[..., 2]) * 2.4, 0, 1.2)     # below 0 = covered

    def all(self, p):
        s, h, t, e = self.parts(p)
        t = smax(t, self.neckline(p) * .5, .03)
        return np.stack([s, h, t, e], -1)

    def dist(self, p):
        return self.all(p).min(-1)


def hexmix(a, b, t):
    return a + (b - a) * np.clip(t, 0, 1)[..., None]


def picture(w, h, cx, top, scale, o, col):
    """RGB and mask, w x h pixels. The crown is at `top`; the head is `scale` pixels high."""
    H = Head(o["turn"], o["tilt"], o["nod"], o["hair"], o["smile"], o["age"], o["face"], o["beard"])
    u = scale / 2.05
    X = (np.arange(w) + .5 - cx) / u; Y = 1.10 - (np.arange(h) + .5 - top) / u
    D = 7.5                                    # a little perspective
    px, py = np.meshgrid(X, Y)
    dirs = np.stack([px, py, np.full_like(px, -D)], -1).astype(np.float32); dirs /= np.sqrt((dirs ** 2).sum(-1, keepdims=True))
    eyeP = np.array([0, 0, D], np.float32)
    # a coarse look first: where is anything at all, and how far away
    f = 6; cd = dirs[f // 2::f, f // 2::f]; ch, cw = cd.shape[:2]; cd = cd.reshape(-1, 3)
    ct = np.full(len(cd), D - 1.6, np.float32); near = np.full(len(cd), 9.0, np.float32); go = np.arange(len(cd))
    for _ in range(40):
        d = H.dist(eyeP + cd[go] * ct[go, None]); near[go] = np.minimum(near[go], d); ct[go] += np.maximum(d, 0) * .75
        go = go[(d > .01) & (ct[go] < D + 2.2)]
        if not len(go):
            break
    reach = 2.2 * f / u
    grid = lambda a, big: ndimage.grey_dilation(a.reshape(ch, cw), 3) if big else ndimage.grey_erosion(a.reshape(ch, cw), 3)
    up = lambda a: a[np.minimum(np.arange(h) // f, ch - 1)][:, np.minimum(np.arange(w) // f, cw - 1)].ravel()
    ok = up(grid((near < reach + .05).astype(np.float32), True)) > 0; first = up(grid(ct, False))
    idx = np.flatnonzero(ok); rd = dirs.reshape(-1, 3)[idx]
    t = np.maximum(first[idx] - reach - .08, D - 1.6); live = np.arange(len(idx)); hit = np.zeros(len(idx), bool)
    for _ in range(80):
        if not len(live):
            break
        d = H.dist(eyeP + rd[live] * t[live, None])
        t[live] += d * .75
        done = np.abs(d) < .0018; hit[live[done]] = True
        live = live[~done & (t[live] < D + 2.2)]
    img = np.zeros((w * h, 3), np.float32); mask = np.zeros(w * h, np.float32); part = np.full(w * h, -1)
    if not hit.any():
        return img.reshape(h, w, 3), mask.reshape(h, w)
    k = idx[hit]; p = eyeP + rd[hit] * t[hit, None]; mask[k] = 1
    mat = H.all(p).argmin(-1); part[k] = mat
    e = .006
    n = np.stack([H.dist(p + np.eye(3, dtype=np.float32)[i] * e) - H.dist(p - np.eye(3, dtype=np.float32)[i] * e) for i in range(3)], -1)
    n /= np.sqrt((n ** 2).sum(-1, keepdims=True)) + 1e-9
    side = o["light"]
    L = np.array([side * .80, .62, .70], np.float32); L /= np.linalg.norm(L)
    dif = n @ L
    # a soft shadow, and darkness gathering in hollows
    sh = np.ones(len(p), np.float32); q = p + n * .02; s = .04
    for _ in range(14):
        d = H.dist(q + L * s); sh = np.minimum(sh, np.clip(.5 + 7 * d / s, 0, 1)); s += max(.05, s * .28)
    ao = np.ones(len(p), np.float32)
    for r in (.05, .12, .26):
        ao -= np.clip(r - H.dist(p + n * r), 0, r) / r * .24
    key = np.clip(dif * .85 + .15, 0, 1) * (.18 + .82 * sh)
    fill = .5 + .5 * n[:, 1]; rim = np.clip(-side * n[:, 0], 0, 1) ** 2 * .16
    lit = np.clip(key * .86 + (.13 * fill + rim) * ao, 0, 1.1) * (.55 + .45 * ao)
    q = H.local(p, H.R); m = q.copy(); m[:, 0] = np.abs(m[:, 0]) / H.w

    def ramp(base, dark, light):               # shadow, half tone, light
        return np.where(lit[:, None] < .5, hexmix(dark, base, lit * 2), hexmix(base, light, (lit - .5) * 1.9))
    skin = col["skin"].astype(np.float32)
    local = np.broadcast_to(skin, (len(p), 3)).copy()
    spot = lambda c, r: np.exp(-(((m - np.array(c, np.float32)) / np.array(r, np.float32)) ** 2).sum(-1))
    warm = np.array([1.05, .74, .68], np.float32)
    front = q[:, 1] > -.95
    for c, r, a in (((.36, -.16, .5), (.2, .16, .4), .38), ((0, -.23, .85), (.12, .09, .12), .34), ((.7, -.05, -.1), (.1, .2, .2), .35)):
        local *= 1 + (warm - 1) * (spot(c, r) * a * front)[:, None]
    ly = m[:, 1] - H.smile * .9 * m[:, 0] ** 2
    up = (ly < -.474 + .012) & (ly > -.523 - .040 * (1 - (m[:, 0] / .16) ** 2)) | (ly >= -.474) & (ly < -.425 + .012 * np.cos(m[:, 0] * 26) - .9 * m[:, 0] ** 2)
    lips = np.clip((up & (m[:, 0] < .205) & (q[:, 2] > .5)).astype(np.float32), 0, 1)
    local = local + (col["lips"] - local) * (lips * .72)[:, None]
    dark = local * np.array([.40, .27, .27], np.float32); light = np.clip(local * 1.12 + np.array([.13, .10, .06]), 0, 1)
    c = ramp(local, dark, light)
    # brows, lashes, mouth line, a shave or a beard
    by = .245 + .055 * np.sin(np.clip((m[:, 0] - .10) / .38, 0, 1) * np.pi * .75) - .015
    brow = np.exp(-((m[:, 1] - by) / (.021 * np.clip(1.25 - (m[:, 0] - .1) * 1.8, .35, 1))) ** 2) * (np.clip((m[:, 0] - .095) / .05, 0, 1) * np.clip((.47 - m[:, 0]) / .08, 0, 1)) * (q[:, 2] > .2)
    c = hexmix(c, col["hair"] * (.35 + .5 * lit[:, None]), brow * .72)
    ex, ey = m[:, 0] - .272, m[:, 1] - .052
    lash = np.exp(-((ey - (.050 - 2.3 * (ex + .012) ** 2)) / .013) ** 2) * (np.abs(ex) < .155) * (q[:, 2] > .4)
    c = hexmix(c, np.array([.10, .06, .05]), lash * .80)
    crease = np.exp(-((ey - (.094 - 1.9 * (ex + .012) ** 2)) / .011) ** 2) * (np.abs(ex) < .15) * (q[:, 2] > .4)
    c = hexmix(c, dark, crease * .5)
    mouth = np.exp(-((ly + .474 - .010 * np.cos(m[:, 0] * 28)) / .009) ** 2) * (m[:, 0] < .215) * (q[:, 2] > .4)
    c = hexmix(c, local * np.array([.30, .13, .13]), mouth * .85)
    nost = np.exp(-(((m - np.array([.046, -.288, .80], np.float32)) / np.array([.030, .017, .07], np.float32)) ** 2).sum(-1))
    c = hexmix(c, local * np.array([.25, .12, .12]), np.clip(nost * 1.2, 0, 1))
    if H.age > 0:
        for pts, s in (((.17, -.24, .30, -.47), .016), ((.17, -.02, .30, -.06), .012)):
            ax, ay, bx, by_ = pts; tt = np.clip(((m[:, 0] - ax) * (bx - ax) + (m[:, 1] - ay) * (by_ - ay)) / ((bx - ax) ** 2 + (by_ - ay) ** 2), 0, 1)
            dd = np.hypot(m[:, 0] - ax - tt * (bx - ax), m[:, 1] - ay - tt * (by_ - ay))
            c = hexmix(c, dark, np.exp(-(dd / s) ** 2) * .6 * H.age * (q[:, 2] > .3))
        for yy in (.48, .56, .64):
            c = hexmix(c, dark, np.exp(-((m[:, 1] - yy - .03 * np.cos(m[:, 0] * 5)) / .010) ** 2) * (m[:, 0] < .34) * (q[:, 2] > .3) * .32 * H.age)
    if H.beard > 0:
        edge = np.clip((-.27 - .42 * np.clip(.42 - m[:, 0], 0, 1) - m[:, 1]) / .16 + .12 * np.sin(q[:, 0] * 47) * np.sin(q[:, 1] * 31), 0, 1)
        stache = np.exp(-((m[:, 1] + .375 + .25 * m[:, 0]) / .045) ** 2) * (m[:, 0] < .27)
        zone = np.maximum(edge * (m[:, 1] > -1.02), stache) * (1 - lips) * (q[:, 2] > -.12)
        c = hexmix(c, col["hair"] * (.35 + .85 * lit[:, None]), zone * min(.93, .25 + .7 * H.beard))
    out = c
    # hair: a sheen in strands
    a = np.arctan2(q[:, 0] + .1, np.maximum(q[:, 1] - .1, .02) + .3) if H.hair != "short" else q[:, 0] * 2 + q[:, 2]
    long = np.clip(-q[:, 1] * 1.6, 0, 1); a = a * (1 - long) + q[:, 0] * 2.2 * long
    rng = np.random.default_rng(3); line = ndimage.gaussian_filter1d(rng.normal(0, 1, 900), 1.1) + ndimage.gaussian_filter1d(rng.normal(0, 3, 900), 6); line /= line.std()
    st = np.interp((a * 130) % 900, np.arange(900), line)
    hl = np.clip(lit * 1.05 + st * (.035 + .075 * lit), 0, 1); hc = col["hair"].astype(np.float32)
    hair = np.where(hl[:, None] < .5, hexmix(hc * .28, hc, hl * 2), hexmix(hc, np.clip(hc * 1.45 + .13, 0, 1), (hl - .5) * 1.7))
    out = np.where((mat == HAIRM)[:, None], hair, out)
    cl = col["cloth"].astype(np.float32); b = H.local(p, H.B)
    folds = .07 * np.sin(b[:, 0] * 11 + np.sin(b[:, 1] * 5) * 1.6) * np.clip(-b[:, 1] - 1.5, 0, 1)
    v = np.clip(lit + folds, 0, 1)
    cloth = np.where(v[:, None] < .5, hexmix(cl * .28, cl, v * 2), hexmix(cl, np.clip(cl * 1.3 + .13, 0, 1), (v - .5) * 1.8))
    trim = np.exp(-((H.neckline(p) + .05) / .030) ** 2); cloth = hexmix(cloth, col["trim"] * (.3 + .8 * v[:, None]), trim)
    out = np.where((mat == CLOTH)[:, None], cloth, out)
    # eyes: they look where the head faces, or at us
    g = (q - np.array([0, .052, .555], np.float32)); g[:, 0] -= np.sign(q[:, 0]) * .272 * H.w
    look = np.array([0, 0, 1], np.float32) * (1 - o["gaze"]) + (H.R.T @ np.array([0, .02, 1], np.float32)) * o["gaze"]
    look /= np.linalg.norm(look); gd = g / (np.sqrt((g ** 2).sum(-1, keepdims=True)) + 1e-6)
    ang = np.arccos(np.clip(gd @ look, -1, 1)); lidsh = np.clip((.050 - g[:, 1]) / .040, .30, 1)
    white = np.array([.88, .83, .76]) * (.34 + .66 * lit[:, None]) * lidsh[:, None]
    iris = col["eyes"] * (.55 + .7 * np.clip(ang / .5, 0, 1))[:, None] * (.45 + .6 * lit[:, None]) * (.55 + .45 * lidsh[:, None])
    eye = np.where((ang < .50)[:, None], iris, white); eye = np.where(((ang > .44) & (ang < .54))[:, None], eye * .5, eye)
    eye = np.where((ang < .21)[:, None], np.array([.035, .03, .03]), eye)
    hv = H.R.T @ np.array([side * .32, .34, 1.0], np.float32); hv /= np.linalg.norm(hv)
    eye = np.where((gd @ hv > .991)[:, None], np.array([.98, .97, .94]), eye)
    out = np.where((mat == EYE)[:, None], eye, out)
    img[k] = np.clip(out, 0, 1)
    img, mask = img.reshape(h, w, 3), mask.reshape(h, w)
    solid = ndimage.binary_fill_holes(ndimage.binary_closing(np.pad(mask, 4) > 0, iterations=3))[4:-4, 4:-4]
    if (solid & (mask == 0)).any():           # pinholes between the parts
        j = ndimage.distance_transform_edt(mask == 0, return_distances=False, return_indices=True)
        img = np.where((solid & (mask == 0))[..., None], img[j[0], j[1]], img)
    return img, solid.astype(np.float32)
