"""Whole paintings from a seed. They come out as plain operations, so an agent
can start from one and then change, add or remove any of it."""
import numpy as np


class Scene:
    def __init__(self, size, mood, seed):
        self.rng = np.random.default_rng(seed)
        self.H = 1000 * size[1] / size[0]
        self.tall = self.H > 1000
        self.k = 1.0 if self.tall else max(.62, self.H / 1150)       # scale of things
        self.ops, self.layers = [], []
        self.flip = bool(self.rng.random() < .5)
        self.u = lambda a, b: float(self.rng.uniform(a, b))
        self.sun = 1 if self.flip else -1

    def on(self, layer, *notes):
        if layer not in self.layers:
            self.layers.append(layer)
        self.now, self.note = layer, notes[0] if notes else None

    def add(self, op, **k):
        o = {"op": op, "layer": self.now}
        if self.note:
            o["note"], self.note = self.note, None
        self.ops.append({**o, **k})

    def pts(self, *p):
        """Rounds, and mirrors the whole picture when it is flipped."""
        return [[round(1000 - float(q[0]) if self.flip else float(q[0]), 1), round(float(q[1]), 1), *[round(float(v), 2) for v in q[2:]]] for q in p]

    def ang(self, a):
        return round(180 - a if self.flip else a, 1)

    # ------------------------------------------------------------ pieces

    def sky(self, hor, clouds=True):
        self.on("sky", "Sky")
        self.add("gradient", colors=["sky_top", "sky_top+sky_low:.45", "sky_low"], to=round(hor * .86))
        self.add("hatch", region=[[0, 0], [1000, 0], [1000, round(hor * .8)], [0, round(hor * .8)]], colors=["sky_top+sky_low:.35", "sky_top+sky_low:.55"],
                 brush="chunk", size=90, length=320, angle=self.ang(-14), cover=.5, opacity=.16, wander=14)
        if not clouds:
            return
        self.on("clouds", "Clouds")
        k = self.k
        for i in range(3):
            w = self.u(330, 560) * k ** .5
            self.add("clouds", at=self.pts([self.u(80, 920), hor * self.u(.56, .76)])[0], width=round(w), height=round(w * self.u(.34, .5)),
                     amount=1.1, sun=.6 * self.sun)
        for i in range(4):
            w = self.u(110, 240)
            self.add("clouds", at=self.pts([self.u(0, 1000), hor * self.u(.12, .42)])[0], width=round(w), height=round(w * self.u(.3, .45)),
                     amount=.5, sun=.6 * self.sun)

    def range(self, hor, height, falls=True):
        """The far mountains: a jagged line, sunlit planes, mist at the foot."""
        u, k = self.u, self.k
        self.on("far", "Far mountains: one pale shape first")
        n = 3 if self.tall else 5
        line = [(-20, hor - height * u(.9, 1.1))]
        peaks, saddles = [line[0]], []
        x = 0
        for i in range(n):
            s = x + 1000 / n * u(.35, .5); x += 1000 / n
            line.append((s - 150 / n * 2, hor - height * u(.66, .78)))
            saddles.append((s, hor - height * u(.52, .68))); line.append(saddles[-1])
            p = (min(x, 1010) + u(-25, 25), hor - height * u(.76, 1.0)); peaks.append(p); line.append(p)
        line.append((1040, hor - height * u(.6, .8)))
        self.add("shape", points=self.pts(*line, (1040, hor + 20), (-20, hor + 20)), color="far", rough=.75)
        self.note = "Light on the planes that face the sun, broken by dry strokes"
        for i, p in enumerate(peaks):
            r = saddles[i] if i < len(saddles) else (p[0] + 90, p[1] + height * .3)
            w, d = min(r[0] - p[0], 190), r[1] - p[1]
            face = [(p[0], p[1] + 2), (p[0] + w * .55, p[1] + d * .5), (p[0] + w, r[1] + 2), (p[0] + w * .85, r[1] + d * .6), (p[0] + w * .45, p[1] + d * .95), (p[0] + w * .12, p[1] + d * .55)]
            for size, cover, cols in ((26, 1.5, ["far_light", "far_light+far:.2"]), (12, 1.0, ["far_light+cloud:.35", "far_light"])):
                self.add("hatch", region=self.pts(*face), colors=cols, brush="flat" if size > 20 else "dry", size=round(size * k, 1), length=round(58 * k),
                         angle=self.ang(float(np.rad2deg(np.arctan2(d, max(w, 1)))) + 14), cover=cover, inside=True, wander=9)
            self.add("hatch", region=self.pts((p[0] - 8, p[1] + 14), (p[0] + w * .1, p[1] + d * .7), (p[0] - w * .2, hor - height * .1), (p[0] - w * .9, hor - height * .25)),
                     colors=["far+near:.22", "far+near:.12", "far+far_light:.15"], brush="chunk", size=round(20 * k, 1), length=round(80 * k), angle=self.ang(112),
                     cover=.7, inside=True, opacity=.7, wander=14)
        if falls:
            for s in self.rng.permutation(len(saddles) - 1)[:2]:
                x, y = saddles[int(s)]
                self.add("bushes", points=self.pts((x - 46 * k, y + 5), (x, y + 9), (x + 50 * k, y + 4)), size=round(17 * k), lumps=1, colors=["grass+far:.6", "grass+far:.75", "grass_light+far:.65"])
                for dx in (-14, 22):
                    self.add("waterfall", at=self.pts([x + dx * k, y + 8])[0], drop=round(height * u(.3, .42)), width=round(u(9, 17) * k, 1), color="water", opacity=.75)
        self.on("far mist", "Mist at the foot of them")
        for i in range(5):
            self.add("mist", at=self.pts([u(0, 1000), hor - height * u(.0, .24)])[0], size=round(height * u(.2, .32)), color="mist", opacity=.6, flat=3, broken=.45)

    def mountain(s,layer,x,y,wl,wr,base,t,note=None):
        u=s.u; H=base-y; k=H/190; g=lambda c:f"{c}+mist:{t}" if t else c
        A=lambda a,b:(x+(a*wl if a<0 else a*wr), base-b*H)
        Q=lambda *q:s.pts(*[A(a,b) for a,b in q]); j=lambda v,e=.022:v+u(-e,e)
        s.on(layer,note or "A mountain: flat shape first")
        left=[(-1.05,-.03),(j(-.86),j(.17)),(j(-.70),j(.33)),(j(-.60),j(.38)),(j(-.44),j(.58)),(j(-.33),j(.66)),(j(-.25),j(.70)),(j(-.13),j(.87))]
        right=[(j(.07),j(.90)),(j(.17),j(.76)),(j(.27),j(.72)),(j(.40),j(.55)),(j(.55),j(.46)),(j(.66),j(.33)),(j(.85),j(.17)),(1.05,-.03)]
        s.add("shape",points=Q(*left,(0,1),*right),color=g("mid"),rough=.32)
        s.note="Rock in shade: long strokes falling with the slope"
        dn=float(np.degrees(np.arctan2(H,wr*.8)))
        rock=[(0,.98),(.2,.74),(.55,.44),(1,.02),(-.1,.02),(-.12,.4),(-.03,.7)]
        for cols,sz,cv,o in ((["mid+near:.35","mid+near:.2","mid"],34,1.2,.65),(["mid_light","mid+mid_light:.5"],24,.8,.6),(["near+mid:.4"],15,.35,.55)):
            s.add("hatch",region=Q(*rock),colors=[g(c) for c in cols],brush="chunk",size=round(sz*k,1),length=round(118*k),angle=s.ang(dn+6),cover=cv,inside=True,opacity=o,wander=8,bend=.07)
        s.note="Snow lying in the shaded gullies"
        s.add("hatch",region=Q((.03,.9),(.22,.7),(.6,.38),(.8,.12),(.2,.15),(.06,.5)),colors=[g("shade"),g("shade+grass_dark:.6"),g("grass_dark")],brush="chunk",size=round(13*k,1),length=round(82*k),angle=s.ang(dn-3),cover=.55,inside=True,wander=9,bend=.10,taper=[.15,.65],opacity=.9)
        s.note="The great snowfield in the sun"
        field=[(.005,1.0),*left[::-1],(-.80,.02),(-.42,.06),(-.55,.17),(-.30,.20),(-.40,.30),(-.16,.33),(-.27,.45),(-.05,.50),(-.13,.61),(.035,.68),(-.03,.78),(.05,.87)]
        s.add("shape",points=Q(*field),color=g("grass_light+grass:.25"),rough=.4,inside=True,edge=round(12*k,1))
        flow=Q((0,.97),(-.12,.72),(-.32,.48),(-.60,.24),(-.98,.02))
        inner=[(0,.97),(-.15,.82),(-.35,.62),(-.62,.34),(-.95,.06),(-.45,.10),(-.32,.28),(-.18,.44),(-.06,.62),(.02,.8)]
        s.add("hatch",region=Q(*inner),colors=[g("grass_light"),g("grass_light"),g("grass_light+grass:.5"),g("grass+far_light:.5")],brush="chunk",size=round(23*k,1),length=round(104*k),flow=flow,cover=1.5,inside=True,wander=9,bend=.09)
        s.add("hatch",region=Q(*inner),colors=[g("grass_dark+grass:.4"),g("grass_dark")],brush="dry",size=round(19*k,1),length=round(100*k),flow=flow,cover=.38,inside=True,wander=10,opacity=.8,bend=.1)
        s.note="Rock breaking through, and shadow cutting back into the snow"
        for a,b,dx,dy in ((.03,.88,-.09,-.10),(.02,.76,-.13,-.12),(-.03,.60,-.16,-.13),(-.08,.47,-.19,-.13),(-.17,.33,-.20,-.12),(-.32,.20,-.22,-.10)):
            for _ in range(2):
                a1,b1=a+u(-.02,.03),b+u(-.04,.04); m=u(.75,1.25)
                s.add("stroke",points=Q((a1+.05,b1+.03),(a1+dx*.5*m,b1+dy*.35*m),(a1+dx*m,b1+dy*m)),color=g("mid+shade:.3"),brush="chunk",size=round(u(9,17)*k,1),taper=[.1,.7],inside=True)
        for _ in range(9):
            b=u(.2,.8); a=-(1-b)*u(.35,.85); L=u(.03,.07)
            s.add("stroke",points=Q((a,b),(a-L*.7,b-L*.9),(a-L*1.5,b-L*2.0)),color=g("mid+shade:.35"),brush="dry",size=round(u(5,9)*k,1),taper=[.2,.7],inside=True)
        s.add("hatch",region=Q((-.02,.95),(-.3,.67),(-.5,.5),(-.3,.45),(0,.75)),colors=[g("cloud")],brush="dry",size=round(12*k,1),length=round(70*k),flow=flow,cover=.5,inside=True,wander=8)
    def haze(s,layer,y,o,sz):
        s.on(layer,"Mist between the ranges")
        for i in range(4): s.add("mist",at=s.pts([s.u(0,1000),y+s.u(-8,8)])[0],size=sz,color="mist",opacity=o,flat=5,broken=.45)

    def hill(s, layer, prof, rises, t=0.0, z=1.0):
        """One rolling hill under the line prof(x), lit on one flank of each rise."""
        u, k = s.u, s.k; g = lambda c: f"{c}+mist:{t}" if t else c
        s.on(layer, "Hills, each nearer one darker and stronger")
        top = [(x, prof(x)) for x in range(-30, 1041, 30)]; Y = float(np.mean([q[1] for q in top]))
        s.add("shape", points=s.pts(*top, (1040, s.H + 20), (-30, s.H + 20)), color=g("grass_dark+grass:.25"), edge=round(12 * z * k))
        for c, wd in zip(rises, (250, 200, 170, 150, 130)):                       # sun on one flank of each rise
            lit = [(x, prof(x)) for x in np.linspace(c - 20, c + wd, 8)] + [(c + wd * .9, prof(c + wd) + s.H * .05), (c + wd * .35, prof(c) + s.H * .085), (c - wd * .25, prof(c) + s.H * .10), (c + wd * .05, prof(c) + s.H * .045)]
            fl = s.pts((c - wd * .1, prof(c)), (c + wd * .5, prof(c + wd * .5) + s.H * .02), (c + wd, prof(c + wd) + s.H * .03))
            s.add("shape", points=s.pts(*lit), color=g("grass_light+grass:.3"), rough=.4, inside=True, edge=round(20 * z * k))
            s.add("hatch", region=s.pts(*lit), colors=[g("grass_light"), g("grass_light+grass:.3"), g("grass_light+grass:.5")], brush="chunk", size=round(32 * z * k), length=round(190 * z * k), flow=fl, cover=1.4, wander=7, inside=True)
            shade = [(c - 10, prof(c) + 6), (c - wd * .3, prof(c) + s.H * .10), (c - wd * .9, prof(c - wd) + s.H * .09), (c - wd * .9, prof(c - wd) + 8)]
            s.add("hatch", region=s.pts(*shade), colors=[g("shade"), g("shade+grass_dark:.5")], brush="chunk", size=round(36 * z * k), length=round(210 * z * k), angle=s.ang(155), cover=1.0, wander=6, inside=True, opacity=.7, taper=[.3, .6])
        s.add("hatch", region=s.pts((-30, Y + s.H * .07), (1030, Y + s.H * .07), (1030, Y + s.H * .22), (-30, Y + s.H * .22)), colors=[g("grass"), g("grass_dark+grass:.5"), g("grass_dark")], brush="chunk",
              size=round(42 * z * k), length=round(420 * z * k), angle=s.ang(4), cover=1.1, wander=5, inside=True, opacity=.7, taper=[.3, .6])

    def slope(self, layer, x, w, top, base, tone=0.0, note=None):
        """A cliff with a sunlit meadow running down its back. Negative w faces it the other way."""
        u = self.u
        h, s = base - top, (f"+mist:{tone:.2f}" if tone else "")
        P = lambda *q: self.pts(*[(x + a * w, base - b * h) for a, b in q])
        A = lambda a: self.ang(a if w > 0 else 180 - a)
        self.on(layer, note or "A slope: flat silhouette first")
        aw = abs(w); k = min(1.4, aw / 520)
        j = lambda v: v + u(-.025, .025)
        cliff = [(0, -.03), (j(.05), .14), (j(.10), .20), (j(.135), .5), (j(.17), .72), (j(.24), .80), (j(.29), .86), (.35, 1.0)]
        back = [(.52, j(.93)), (.8, j(.83)), (1.05, j(.70)), (1.25, j(.50)), (1.42, j(.26)), (1.62, .08), (1.8, -.03)]
        self.add("shape", points=P(*cliff, *back), color="mid" + s, rough=.4)
        self.note = "Rock: long marks down the face"
        rock = [(.04, .02), (.14, .5), (.2, .76), (.33, .9), (.5, .84), (.72, .72), (.74, .5), (.6, .3), (.4, .1), (.3, 0)]
        for cols, sz, cv, o in ((["mid+near:.35" + "", "mid+near:.2"], 40, .9, .6), (["mid_light", "mid+mid_light:.5"], 26, .9, .55), (["mid_light+far_light:.3", "mid+near:.5"], 9, .45, .6)):
            cols = [c if not tone else c.split("+")[0] + s for c in cols]
            self.add("hatch", region=P(*rock), colors=cols, brush="flat" if sz > 10 else "dry", size=round(sz * k, 1), length=round(130 * k), angle=A(97 if sz > 10 else 104),
                     cover=cv, inside=True, opacity=o, wander=6, bend=.04)
        self.note = "Sunlit grass sweeping down the back"
        g = lambda c, m=0: c if tone + m < .02 else f"{c}+mist:{tone * .8 + m:.2f}"
        meadow = [(.355, .985), (.52, .92), (.8, .82), (1.06, .69), (1.26, .49), (1.43, .25), (1.7, .04), (1.3, .05), (1.0, .08), (.66, .055), (.38, .085),
                  (.52, .20), (.68, .33), (.77, .48), (.76, .60), (.66, .65), (.72, .71), (.56, .76), (.36, .80), (.47, .87)]
        self.add("shape", points=P(*meadow), color=g("grass_light"), rough=.35, inside=True, edge=round(17 * k, 1))
        flow = P((.38, .96), (.62, .84), (.88, .66), (1.0, .45), (.86, .24), (.5, .10))
        inner = [(.40, .955), (.8, .80), (1.05, .67), (1.24, .47), (1.42, .22), (1.6, .07), (1.2, .08), (.7, .09), (.46, .11), (.70, .30), (.82, .48), (.80, .62), (.74, .70), (.6, .78), (.42, .82), (.52, .88)]
        self.add("hatch", region=P(*inner), colors=[g("grass_light"), g("grass_light"), g("grass_light+grass:.4"), g("grass_light+cloud:.15")], brush="chunk",
                 size=round(24 * k, 1), length=round(95 * k), flow=flow, cover=1.3, inside=True, wander=9)
        self.add("hatch", region=P(*inner), colors=[g("grass")], brush="dry", size=round(20 * k, 1), length=round(110 * k), flow=flow, cover=.35, inside=True, wander=7, opacity=.8)
        self.note = "Shadow cutting back into the grass, and a few dark tufts"
        for a, b, dx, dy in ((.35, .81, .22, -.035), (.45, .88, .15, -.03), (.62, .66, .16, .035), (.74, .57, .10, .02), (.74, .42, .1, .07), (.62, .27, .13, .09), (.44, .13, .2, .07)):
            for _ in range(2):
                a1, b1 = a + u(-.03, .03), b + u(-.03, .03)
                self.add("stroke", points=P((a1 - .06, b1), (a1 + dx * .5, b1 + dy * .7), (a1 + dx * u(.8, 1.2), b1 + dy)), color="mid" + s, brush="chunk", size=round(u(9, 19) * k, 1), taper=[.1, .7], inside=True)
        for _ in range(9):
            a = u(.6, 1.2); b = u(.45, .86 - (a - .5) * .35)
            self.add("stroke", points=P((a, b), (a + u(.02, .06), b - u(.01, .03))), color="mid+grass:.25" + s, brush="flat", size=round(u(5, 10) * k, 1), taper=[.2, .6], inside=True)

    def cliff(self, hor, top, reach, bottom):
        """A dark wall close by, at the side: it frames the picture."""
        u, k = self.u, self.k; H = hor - top
        X = lambda a: 1000 - reach * a
        P = lambda *q: self.pts(*[(X(a), hor - b * H) for a, b in q])
        self.on("near", "A dark wall at the side, for depth")
        down = (bottom - hor) / H
        wall = [(-.05, 1.02), (.10, .94), (.2, .76), (.27, .60), (.36, .5), (.42, .33), (.52, .28), (.60, .26), (.68, .1), (.8, .06), (.92, -.02), (1.05, -down * .3), (.7, -down * .9), (-.05, -down)]
        self.add("shape", points=P(*wall), color="near", rough=.55)
        self.note = "Rock marks, all falling the same way"
        face = [(0, .98), (.1, .9), (.3, .5), (.6, .22), (.85, 0), (.3, .02), (0, .1)]
        for cols, sz, cv, o in ((["near_light", "near+near_light:.5"], 42, .9, .55), (["near+bush:.4"], 26, .6, .6), (["near_light+mid_light:.5"], 12, .5, .5)):
            self.add("hatch", region=P(*face), colors=cols, brush="flat" if sz > 20 else "dry", size=round(sz * k, 1), length=round(150 * k), angle=self.ang(108), cover=cv, inside=True, opacity=o, wander=7, bend=.04)
        self.note = "Grass at its foot, catching the light"
        apron = [(-.05, .26), (.18, .17), (.42, .07), (.78, -.015), (.6, -down * .35), (.3, -down * .30), (-.05, -down * .42)]
        self.add("shape", points=P(*apron), color="grass", rough=.35, inside=True, edge=round(20 * k))
        flow = P((-.05, .16), (.3, .05), (.85, -.06))
        self.add("hatch", region=P(*apron), colors=["grass", "grass+grass_light:.6", "grass_light+grass:.3"], brush="chunk", size=round(26 * k), length=round(130 * k), flow=flow, cover=1.5, wander=8, inside=True)
        self.add("hatch", region=P(*apron), colors=["shade", "near"], brush="chunk", size=round(15 * k), length=round(120 * k), flow=flow, cover=.4, wander=9, inside=True, taper=[.2, .7])
        self.add("bushes", points=P((-.03, .20), (.12, .15), (.3, .09), (.44, .05)), size=round(30 * k), colors=["bush", "bush+near:.4"], light="bush+grass:.35")

    def field(self, hor):
        """The valley floor: long flat strokes, tiny far away, wide up close."""
        H, k = self.H, self.k; D = H - hor
        self.on("ground", "Valley floor: middle green first, hazier far away")
        self.add("shape", points=[[-5, round(hor)], [1005, round(hor)], [1005, H + 5], [-5, H + 5]], color="grass_dark+mid:.35", fade=["grass_dark+shade:.45", round(hor), round(H)])
        full = [[-60, round(hor + 4)], [1060, round(hor + 4)], [1060, H + 20], [-60, H + 20]]
        pr = [round(hor - D * .10), round(H)]
        band = lambda a, b: [[-40, round(hor + D * a)], [1040, round(hor + D * a)], [1040, round(hor + D * b)], [-40, round(hor + D * b)]]
        com = dict(brush="chunk", inside=True, bend=.015, perspective=pr)
        self.add("hatch", region=full, colors=["grass_dark", "grass_dark+shade:.35", "grass_dark+grass:.22"], size=74, length=640, cover=1.3, wander=2.5, opacity=.8, **com)
        self.note = "Cloud shadow lying across it in broad bands"
        at = .0
        while at < .95:
            w = .035 + at * .16
            self.add("hatch", region=band(at, min(1, at + w)), colors=["shade", "shade+mid:.3", "shade+grass_dark:.4"], size=52, length=760, cover=1.1, wander=2, opacity=.85, taper=[.3, .6], **com)
            at += w * self.u(2.2, 3.2)
        self.note = "Sun between the shadows, strongest far away"
        at = .035
        for i in range(3):
            w = .03 + at * .22
            self.add("hatch", region=band(at, at + w), colors=[["grass_light", "grass_light+grass:.5"], ["grass+grass_light:.5", "grass"], ["grass", "grass+grass_dark:.4"]][i],
                     size=44, length=820, cover=[1.5, .8, .5][i], wander=1.8, taper=[.3, .6], dry=.8, **com)
            at += w + .07 + at * .7
        self.note = "Woods and stones where the slopes meet the ground"
        for i in range(4):
            x, w = self.u(0, 900), self.u(50, 150)
            self.add("bushes", points=self.pts((x, hor + 5), (x + w * .5, hor + 7), (x + w, hor + 5)), size=round(self.u(12, 24) * k), colors=["mid+grass_dark:.5", "shade+grass_dark:.4"])
        self.note = "Stones"
        for _ in range(5):
            x, t = self.u(100, 800), self.u(.12, .6); y, s = hor + D * t, (20 + 60 * t) * k
            self.add("shape", points=self.pts((x - s, y), (x - s * .6, y - s * .16), (x - s * .1, y - s * .3), (x + s * .5, y - s * .14), (x + s, y)), color="near", rough=.5)

    def stream(self, hor, end=.62):
        D = self.H - hor; x = self.u(330, 560); t = .025; side = 1; pts = [(x, hor + D * t)]
        while t < end:
            run = (30 + 470 * t) * self.u(.45, 1.25)
            nx = float(np.clip(x + side * run, 60, 760)); drop = (.010 + t * .10) * self.u(.6, 1.4)
            pts += [(x + (nx - x) * .5, hor + D * (t + drop * .35)), (nx, hor + D * (t + drop))]      # a flat reach
            t += drop + .008 + t * self.u(.03, .13); x = nx - side * run * self.u(0, .15)
            pts.append((x, hor + D * t))                                                               # then a short bend
            side = -side if self.rng.random() < .85 else side
        pts.append((-60, hor + D * (t + .05)))
        self.on("water", "A water trail leading the eye in")
        self.add("stream", points=self.pts(*pts), width=round(24 * self.k, 1))

    def ledge(self, top, figures=True):
        """Ground right at our feet, with bushes along the bottom."""
        H, u, k = self.H, self.u, self.k; h = H - top
        P = lambda *q: self.pts(*[(a * 1000, H - b * h) for a, b in q])
        self.on("front", "The ledge we stand on")
        self.add("shape", points=P((.10, -.1), (.17, .30), (.19, .62), (.30, .74), (.42, .70), (.47, .80), (.60, .72), (.66, .80), (.72, 1.0), (.84, 1.05), (1.02, 1.22), (1.02, -.1)), color="near+bush:.35", rough=.5)
        self.note = "Its top catches the sun"
        for q, fl in (([(.19, .62), (.30, .73), (.45, .69), (.62, .71), (.72, .60), (.60, .38), (.42, .30), (.3, .36)], [(.2, .66), (.45, .56), (.7, .34)]),
                      ([(.73, .98), (.84, 1.03), (1.02, 1.2), (1.02, .72), (.88, .70), (.76, .80)], [(1.02, 1.1), (.86, .95), (.72, .84)])):
            self.add("shape", points=P(*q), color="grass", rough=.6, inside=True, edge=round(26 * k))
            self.add("hatch", region=P(*q), colors=["grass", "grass+grass_light:.35", "grass+grass_dark:.3"], brush="chunk", size=round(40 * k), length=round(170 * k), flow=P(*fl), cover=1.5, wander=10, inside=True)
            self.add("hatch", region=P(*q), colors=["near+bush:.35", "shade"], brush="chunk", size=round(20 * k), length=round(130 * k), flow=P(*fl), cover=.3, wander=16, inside=True, taper=[.1, .7])
        self.note = "Bushes along the bottom"
        self.add("bushes", points=P((.08, .02), (.24, .14), (.4, .26), (.52, .18), (.7, .28), (.88, .42), (1.02, .5)), size=round(88 * k), colors=["bush", "bush+near:.35", "bush"], light="bush+grass:.28")
        self.add("shape", points=P((.06, -.1), (.24, .08), (.42, .2), (.55, .12), (.72, .22), (.9, .36), (1.03, .42), (1.03, -.1)), color="bush")
        if figures:
            self.on("life", "Someone to give it scale")
            hh = 60 * k
            y = H - .93 * h
            self.add("figure", at=self.pts([800, y])[0], height=round(hh), facing=-self.sun)


def finish(s):
    s.on("air", "A last breath of air over everything")
    s.add("mist", at=s.pts([150, 0])[0], size=round(s.H * .62), color="sky_low", opacity=.13, flat=1.1, broken=0)


def valley(s):
    hor = s.H * (s.u(.60, .68) if s.tall else .62); H = s.H
    kind = int(s.rng.integers(3))
    s.sky(hor); s.range(hor, H * (.33 if s.tall else .40), falls=kind != 1)
    if kind == 0:                            # two slopes stepping down to one side
        s.slope("slope 1", s.u(560, 640), s.u(330, 420), hor - H * s.u(.12, .16), hor + 6, .34, "A smaller slope, further off, paler")
        s.slope("slope 2", s.u(-40, 40), s.u(520, 600), hor - H * s.u(.22, .28), hor + 12, .06)
    elif kind == 1:                          # a gorge: slopes facing each other
        s.slope("slope 1", s.u(300, 360), s.u(300, 360), hor - H * s.u(.11, .15), hor + 4, .42, "A smaller slope, further off, paler")
        s.slope("slope 2", s.u(330, 380), -s.u(470, 540), hor - H * s.u(.22, .27), hor + 10, .14)
        s.slope("slope 3", s.u(560, 620), s.u(480, 560), hor - H * s.u(.27, .33), hor + 16)
    else:                                    # one great slope, and a wall beside it
        s.slope("slope 1", s.u(20, 90), s.u(300, 360), hor - H * s.u(.10, .14), hor + 6, .34, "A smaller slope, further off, paler")
        s.slope("slope 2", s.u(300, 380), s.u(620, 720), hor - H * s.u(.25, .31), hor + 12, .04)
    s.on("slope mist", "Air between the slopes and us")
    s.add("mist", at=s.pts([s.u(250, 700), hor - 20])[0], size=70, color="mist", opacity=.4, flat=4, broken=.4)
    s.field(hor); s.stream(hor)
    if kind != 1:
        s.cliff(hor + H * .035, H * s.u(.32, .42), s.u(260, 340), hor + H * .15)
    s.ledge(H * .845)
    s.add("birds", at=s.pts([s.u(300, 640), hor - H * s.u(.18, .34)])[0], spread=90, count=16)
    finish(s)


def hills(s):
    hor = s.H * .56; u, k = s.u, s.k
    s.sky(hor); s.range(hor, s.H * .2, falls=False)
    for i, (y, t) in enumerate(((.54, .55), (.61, .36), (.70, .18), (.82, 0))):
        c1, c2, up = u(120, 420), u(600, 900), s.H * u(.035, .06)
        prof = lambda x: s.H * y + up * .8 - up * 1.6 * np.exp(-((x - c1) / 210) ** 2) - up * 1.1 * np.exp(-((x - c2) / 170) ** 2)
        top = [(x, prof(x)) for x in range(-30, 1041, 30)]
        z = .45 + .3 * i; g = lambda c: f"{c}+mist:{t}" if t else c
        s.hill(f"hill {i + 1}", prof, (c1, c2), t, z)
        for c in range(3 if i < 3 else 0):
            cx = u(60, 940)
            for _ in range(int(u(3, 7))):
                x = cx + s.rng.normal(0, 45 * z); yy = float(np.interp(x, *zip(*top)))
                s.add("tree", at=s.pts([x, yy + 10 * z])[0], height=round(105 * z * k * u(.6, 1.1)), kind="pine", color=g("bush"), light=g("grass_dark"))
        if i < 3:
            s.on(f"hill mist {i + 1}")
            s.add("mist", at=s.pts([u(200, 800), s.H * (y + .07)])[0], size=60, color="mist", opacity=.4 - .1 * i, flat=6, broken=.4)
    s.on("front", "Bushes and a tall tree close by")
    s.add("tree", at=s.pts([890, s.H * .98])[0], height=round(s.H * .5), kind="pine", color="bush", light="bush+grass:.4")
    s.add("tree", at=s.pts([965, s.H * 1.0])[0], height=round(s.H * .4), kind="pine", color="bush", light="bush+grass:.3")
    s.add("shape", points=s.pts((-20, s.H - 6), (250, s.H - 2), (1020, s.H * .985), (1020, s.H + 30), (-20, s.H + 30)), color="bush")
    s.add("bushes", points=s.pts((-20, s.H * .98), (250, s.H + 8), (600, s.H + 14), (1020, s.H * .97)), size=round(80 * k), light="bush+grass:.35")
    s.add("figure", at=s.pts([330, s.H * .885])[0], height=round(62 * k), facing=s.sun)
    s.add("birds", at=s.pts([420, s.H * .4])[0], spread=100, count=12)
    finish(s)


def lake(s):
    hor = s.H * .58; u, k = s.u, s.k; D = s.H - hor
    s.sky(hor); s.range(hor, s.H * .36)
    s.slope("slope 1", u(-60, 40), u(250, 310), hor - s.H * u(.10, .14), hor + 4, .3)
    s.slope("slope 2", u(960, 1060), -u(330, 390), hor - s.H * u(.17, .22), hor + 6, .05)
    s.on("water", "Still water: the sky upside down, then flat strokes")
    full = [[-60, round(hor)], [1060, round(hor)], [1060, round(s.H) + 20], [-60, round(s.H) + 20]]
    s.add("gradient", colors=["mist+far:.35", "sky_low+sky_top:.55", "sky_top+near:.45"], **{"from": round(hor), "to": round(s.H)})
    s.ops.pop(); s.add("shape", points=full, color="mist+far:.3", fade=["sky_top+near:.4", round(hor), round(s.H)], note="Still water: flat colour, darker toward us")
    pr = [round(hor - D * .08), round(s.H)]
    s.add("hatch", region=s.pts((-20, hor), (460, hor), (330, hor + D * .34), (150, hor + D * .42), (-20, hor + D * .36)), colors=["mid+mist:.15", "mid+sky_top:.3"], brush="chunk", size=34, length=520, cover=2.2, perspective=pr, wander=.8, bend=.008, opacity=.5, inside=True, taper=[.3, .6])
    s.add("hatch", region=s.pts((560, hor), (1020, hor), (1020, hor + D * .5), (820, hor + D * .46), (660, hor + D * .3)), colors=["mid", "mid+sky_top:.25"], brush="chunk", size=34, length=520, cover=2.2, perspective=pr, wander=.8, bend=.008, opacity=.5, inside=True, taper=[.3, .6])
    s.add("hatch", region=full, colors=["sky_low", "cloud", "water"], brush="dry", size=26, length=420, cover=.3, perspective=pr, wander=1, bend=.01, opacity=.6, inside=True, taper=[.3, .6])
    s.on("shore", "A lit shoreline")
    s.add("hatch", region=[[-20, round(hor - 5)], [1020, round(hor - 5)], [1020, round(hor + 4)], [-20, round(hor + 4)]], colors=["grass", "grass_dark", "grass_light"], brush="chunk", size=9, length=150, cover=2, wander=1, bend=.01)
    s.ledge(s.H * .85)
    s.add("birds", at=s.pts([u(400, 560), hor - s.H * .1])[0], spread=90, count=14)
    finish(s)


def ranges(s):
    """Range behind range of snow mountains over rolling snowfields. Best with the mood alpine."""
    hor = s.H * .56; s.flip = False; f = s.H / 562
    far = s.range

    def many(hor, height, falls=False):
        far(hor - 28, height * 1.55, False)
        for i, (x, y, l, r) in enumerate(((130, 150, 190, 200), (905, 158, 200, 190), (400, 172, 170, 170))):
            s.mountain(f"range b{i}", x + s.u(-30, 30), hor - (315 - y) * f, l, r, hor + 4, .40, "The second range, paler")
        s.haze("haze 1", hor - 8, .55, 46)
        x0 = s.u(400, 620)
        for i, (x, y, l, r) in enumerate(((x0 - 520, 196, 170, 210), (x0 + 235, 128, 210, 230), (x0 - 245, 196, 170, 170), (x0, 70, 270, 270))):
            s.mountain(f"range c{i}", x, hor - (315 - y) * f, l, r, hor + 22, .13 if i == 3 else .2, "The great peak" if i == 3 else "The main range")
        s.haze("haze 2", hor + 14, .6, 34)
    s.range = many
    hills(s)


def portrait(s):
    """An invented sitter before a loosely brushed wall."""
    r, u, H = s.rng, s.u, s.H
    pick = lambda *a: a[int(r.integers(len(a)))]
    h = min(H * .42, 520 if s.tall else 420); light = pick(-1, 1); turn = light * u(.15, .55)
    wall = pick("#5b5a4a", "#3f4a4d", "#6b5446", "#4a3f4f", "#7a7f78", "#51604f")
    s.flip = False
    s.on("wall", "A quiet wall, lighter on the side where the face is dark")
    s.add("gradient", colors=[wall + "+near:.3", wall, wall + "+near:.5"])
    full = [[-40, -40], [1040, -40], [1040, round(H) + 40], [-40, round(H) + 40]]
    s.add("hatch", region=full, colors=[wall, wall + "+near:.35", wall + "+far:.2"], brush="chunk", size=150, length=300, angle=70, cover=3, opacity=.3, wander=22, inside=True)
    s.add("mist", at=[500 - light * 260, round(H * .42)], size=round(h * .8), color=wall + "+#d8cbb0:.35", opacity=.5, flat=1, broken=.2)
    s.on("sitter", "The sitter")
    beard = float(r.random() < .3) * u(.4, 1)
    s.add("portrait", at=[round(500 - turn * 40), round(H * (.13 if s.tall else .08))], height=round(h), turn=round(turn, 2), tilt=round(u(-.3, .3), 2), nod=round(u(-.15, .2), 2),
          hair=pick("short", "short", "bald") if beard else pick("long", "long", "bun", "short"), hair_color=pick("#4a2c1c", "#1e1714", "#7a4a26", "#a8804c", "#8a8580"),
          skin=pick("#d6a283", "#c98f6d", "#a56f4c", "#7c5236", "#5a3a28"), eyes=pick("#5a3d25", "#3a2417", "#4f6b5a", "#4a6a8a"), smile=round(u(.1, .7), 2), age=round(max(0, u(-.5, .9)), 2),
          face=round(u(-.6, .6), 2), beard=round(beard, 2), clothes=pick("#7d3b32", "#2f4a58", "#a99c80", "#2f2f35", "#5f6b3f", "#8a5a2c"), trim=pick("#d8cbb0", "#b8923f", "#2a2522"), light=light)


SCENES = {"ranges": ranges, "valley": valley, "hills": hills, "lake": lake, "portrait": portrait}


def compose(scene="valley", size=(1200, 1800), mood="day", seed=1):
    s = Scene(size, mood, seed)
    SCENES[scene](s)
    return {"plein": 1, "title": f"{scene}, {mood}", "size": list(size), "mood": mood, "seed": seed, "layers": s.layers, "ops": s.ops}
