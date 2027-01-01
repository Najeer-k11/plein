import json
import os
import subprocess
import sys
import tempfile
import unittest

import numpy as np

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, "src"))
from plein import cli                                             # noqa: E402
from plein.brushes import BRUSHES                                 # noqa: E402
from plein.moods import K, MOODS                                  # noqa: E402
from plein.ops import OPS, PaintError, check, render              # noqa: E402
from plein.scenes import SCENES, compose                          # noqa: E402

SAMPLE = {
    "gradient": {"colors": ["sky_top", "sky_low"]}, "shape": {"points": [[100, 100], [900, 200], [500, 900]], "color": "far", "rough": .5, "edge": 10},
    "stroke": {"points": [[100, 200], [800, 300, .5]], "color": "grass"}, "hatch": {"region": [[100, 100], [900, 100], [500, 800]], "colors": ["grass", "shade"]},
    "smear": {"points": [[500, 300], [500, 800]]}, "mist": {"at": [500, 500], "size": 200, "color": "mist"}, "clouds": {"at": [500, 400], "width": 400},
    "bushes": {"points": [[100, 800], [900, 800]], "light": "grass"}, "tree": {"at": [500, 900], "height": 400, "light": "grass"},
    "waterfall": {"at": [500, 200], "drop": 300}, "stream": {"points": [[500, 500], [600, 550], [300, 700], [500, 900]]},
    "mountain": {"at": [500, 200], "width": 700, "base": 800}, "range": {"base": 700, "height": 400}, "slope": {"at": [400, 300], "width": 800, "base": 800},
    "cliff": {"side": "left", "top": 200, "base": 700}, "ground": {"horizon": 600}, "hill": {"points": [[0, 600], [300, 500], [700, 620], [1000, 560]], "surface": "snow"}, "ledge": {"top": 750},
    "portrait": {"at": [500, 100], "height": 400, "detail": 0}, "study": {"image": os.path.join(ROOT, "references", "lake-dusk.jpg"), "detail": 0},
    "lightning": {"points": [[500, 0], [450, 400], [520, 900]]},
    "birds": {"at": [500, 300]}, "figure": {"at": [500, 800], "height": 200},
}


def arr(doc, w=None):
    return np.asarray(render(doc, w).c.image()).astype(int)


def doc(*ops):
    return {"size": [200, 200], "mood": "day", "ops": list(ops)}


class Plein(unittest.TestCase):
    def test_every_op_leaves_paint(self):
        self.assertEqual(set(SAMPLE), set(OPS))
        base = {"op": "shape", "points": [[0, 0], [1000, 0], [1000, 480], [0, 480]], "color": "#808080"}
        for n, o in SAMPLE.items():
            self.assertGreater(np.abs(arr(doc(base, {"op": n, **o})) - arr(doc(base))).sum(), 500, n)

    def test_every_brush(self):
        for b in BRUSHES:
            self.assertGreater(np.abs(arr(doc({"op": "stroke", "points": [[100, 500], [900, 500]], "color": "near", "brush": b, "size": 60})) - arr(doc())).sum(), 2000, b)

    def test_inside_stays_inside(self):
        shape = {"op": "shape", "points": [[300, 300], [700, 300], [700, 700], [300, 700]], "color": "far"}
        a = arr(doc(shape)); b = arr(doc(shape, {"op": "stroke", "points": [[0, 500], [1000, 500]], "size": 100, "color": "accent", "inside": True}))
        d = np.abs(a - b).sum(2)
        self.assertEqual(d[:, :58].sum() + d[:, 142:].sum(), 0); self.assertGreater(d.sum(), 1000)

    def test_scenes_moods_sizes(self):
        for m in MOODS.values():
            self.assertEqual(len(m), len(K))
        for s in [x for x in SCENES if x != "portrait"]:
            for size in ((200, 300), (320, 180), (200, 200)):
                for seed in range(4):
                    d = compose(s, size, "day", seed)
                    self.assertEqual(check(d), [])
                json.dumps(d); render(d, 160)

    def test_same_seed_same_picture(self):
        d = compose("lake", (160, 240), "dusk", 5)
        self.assertTrue((arr(d) == arr(json.loads(cli.dump(d)))).all())

    def test_insert_keeps_the_rest(self):
        d = compose("hills", (160, 240), "day", 2); a = arr(d)
        cli.add(d, {"op": "birds", "at": [-5000, 10], "layer": "sky"}, 3)
        self.assertTrue((a == arr(d)).all())

    def test_mistakes_are_explained(self):
        for bad, word in (({"op": "strok"}, "unknown op"), ({"op": "stroke", "color": "far"}, "needs 'points'"),
                          ({"op": "birds", "at": [1, 1], "colour": "far"}, "doesn't know"), ({"op": "stroke", "points": [1, 2], "color": "far"}, "list of [x, y]")):
            self.assertIn(word, " ".join(check(doc(bad))))
        with self.assertRaisesRegex(PaintError, "unknown colour"):
            render(doc({"op": "birds", "at": [1, 1], "color": "blurple"}))

    def test_references(self):
        refs = cli.references(); self.assertGreater(len(refs), 5)
        for n in refs:
            self.assertEqual(check(cli.load(cli.reference_path(n, "json"))), [], n); self.assertTrue(os.path.exists(cli.reference_path(n, "jpg")), n)
        self.assertGreater(cli.reference_sheet().width, 1000)

    def test_mcp(self):
        with tempfile.TemporaryDirectory() as t:
            f = os.path.join(t, "p.json"); png = os.path.join(t, "p.png")
            calls = [("guide", {}), ("new_painting", {"file": f, "scene": "blank", "width": 200, "height": 200}),
                     ("paint", {"file": f, "ops": [{"op": "gradient", "colors": ["sky_top", "sky_low"]}]}), ("paint", {"file": f, "ops": [{"op": "nope"}]}),
                     ("look", {"file": f, "grid": True, "crop": [0, 0, 500, 500]}), ("export", {"file": f, "out": png}), ("remove", {"file": f, "numbers": [0]}), ("new_painting", {"file": f})]
            msgs = [{"method": "initialize", "params": {}}, {"method": "tools/list"}] + [{"method": "tools/call", "params": {"name": n, "arguments": a}} for n, a in calls]
            r = subprocess.run([os.path.join(ROOT, "bin", "plein"), "mcp"], input="".join(json.dumps({"jsonrpc": "2.0", "id": i, **m}) + "\n" for i, m in enumerate(msgs)),
                               capture_output=True, text=True, timeout=120)
            out = [json.loads(x)["result"] for x in r.stdout.splitlines()]
            self.assertEqual(len(out), len(msgs), r.stderr)
            self.assertEqual([bool(x.get("isError")) for x in out[2:]], [False, False, False, True, False, False, False, True])
            self.assertEqual(out[4]["content"][1]["type"], "image"); self.assertTrue(os.path.getsize(png) > 100)


if __name__ == "__main__":
    unittest.main()
