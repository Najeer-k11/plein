"""plein: painting with real brush strokes, for agents: landscapes, portraits, studies from pictures."""
import argparse
import json
import os
import shutil
import subprocess
import sys
import tempfile

from PIL import Image, ImageDraw, ImageFont, ImageOps

from . import __version__
from .brushes import BRUSHES
from .guide import guide
from .moods import MOODS
from .ops import OPS, TICKS, PaintError, check, render
from .scenes import SCENES, compose


def load(path):
    try:
        with (sys.stdin if path == "-" else open(path, encoding="utf-8")) as f:
            doc = json.load(f)
    except FileNotFoundError:
        raise PaintError(f"no such file: {path}") from None
    except json.JSONDecodeError as e:
        raise PaintError(f"{path} is not valid JSON: {e}") from None
    if not isinstance(doc, dict):
        raise PaintError(f"{path}: a painting is a JSON object")
    here = os.path.dirname(os.path.abspath(path)) if path != "-" else os.getcwd()
    for o in doc.get("ops", []) if isinstance(doc.get("ops"), list) else []:      # pictures lie beside the painting
        if isinstance(o, dict) and o.get("op") == "study" and isinstance(o.get("image"), str):
            o["image"] = os.path.normpath(os.path.join(here, os.path.expanduser(o["image"])))
    return doc


def new_study(image, size=None, focus=(), detail=.6, loose=.5, seed=1):
    image = os.path.abspath(os.path.expanduser(image))
    try:
        with Image.open(image) as im:
            im = ImageOps.exif_transpose(im); w, h = im.size
    except (OSError, Image.DecompressionBombError) as e:
        raise PaintError(f"cannot read the picture {image}: {e}") from None
    if not size:
        size = [1200, round(1200 * h / w)] if h >= w else [round(1200 * w / h), 1200]
    o = {"op": "study", "layer": "study", "image": image, "detail": detail, "loose": loose}
    if focus:
        o["focus"] = [list(f) for f in focus]
    return valid({"plein": 1, "title": f"study of {os.path.basename(image)}", "size": size, "mood": "day", "seed": seed, "layers": ["study"], "ops": [o]})


REFS = os.path.join(os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))), "references")


def references():
    """name -> title and about, for every reference that is really there."""
    try:
        with open(os.path.join(REFS, "index.json"), encoding="utf-8") as f:
            return {k: v for k, v in json.load(f).items() if os.path.exists(os.path.join(REFS, k + ".json"))}
    except FileNotFoundError:
        return {}


def reference_path(name, kind):
    if name not in references():
        raise PaintError(f"no reference '{name}'. There are: {', '.join(references())}")
    return os.path.join(REFS, f"{name}.{kind}")


def reference_sheet():
    """All references on one page, with their names."""
    names = [n for n in references() if os.path.exists(os.path.join(REFS, n + ".jpg"))]
    if not names:
        raise PaintError("the references folder is empty")
    w, h, cols = 380, 250, 3
    sheet = Image.new("RGB", (cols * w + 20, -(-len(names) // cols) * h + 20), "#22252b"); d = ImageDraw.Draw(sheet); f = ImageFont.load_default(18)
    for i, n in enumerate(names):
        with Image.open(os.path.join(REFS, n + ".jpg")) as im:
            im = ImageOps.fit(im.convert("RGB"), (w - 20, h - 46), centering=(.5, .45))
        x, y = 20 + i % cols * w, 20 + i // cols * h
        sheet.paste(im, (x, y)); d.text((x, y + h - 42), f"{i + 1}. {n}", "#f0ede6", f)
    return sheet


def reference_text():
    return "\n".join(f"{i + 1}. {k}: {v['title']}. {v['about']}" for i, (k, v) in enumerate(references().items()))


def dump(doc):
    """One operation per line, so that it is easy to read and to edit."""
    head = {k: v for k, v in doc.items() if k != "ops"}
    lines = [f" {json.dumps(k)}: {json.dumps(v, ensure_ascii=False)}," for k, v in head.items()]
    ops = ",\n".join("  " + json.dumps(o, ensure_ascii=False) for o in doc["ops"])
    return "{\n" + "\n".join(lines) + '\n "ops": [\n' + ops + "\n ]\n}\n"


def save(doc, path):
    tmp = f"{path}.part"
    with open(tmp, "w", encoding="utf-8") as f:
        f.write(dump(doc))
    os.replace(tmp, path)


def parse_size(s):
    try:
        w, h = (int(v) for v in s.lower().split("x"))
        assert 16 <= w <= 8000 and 16 <= h <= 8000
        return [w, h]
    except (ValueError, AssertionError):
        raise PaintError(f"size '{s}' should look like 1200x1800, 16 to 8000") from None


def new(scene, size, mood, seed):
    if scene == "blank":
        return {"plein": 1, "title": "untitled", "size": size, "mood": mood, "seed": seed, "layers": [], "ops": []}
    return compose(scene, size, mood, seed)


def look(doc, width=900, upto=None, grid=False, crop=None, layer=None):
    """The picture for checking the work. crop is x0,y0,x1,y1 in canvas units."""
    full = width
    if crop:
        full = min(6000, round(width * 1000 / max(20, crop[2] - crop[0])))
    p = render(doc, full, upto)
    if layer:
        if layer not in p.c.order:
            raise PaintError(f"no layer '{layer}'. Layers: {', '.join(p.c.order)}")
        p.c.order = [layer]
    im = p.c.image()
    s = p.c.s; x0, y0 = 0, 0
    if crop:
        x0, y0 = max(0, crop[0]), max(0, crop[1])
        box = [round(x0 * s), round(y0 * s), min(im.width, round(crop[2] * s)), min(im.height, round(crop[3] * s))]
        if box[2] <= box[0] or box[3] <= box[1]:
            raise PaintError(f"crop is outside the canvas, which is 1000 x {p.c.H:.0f}")
        im = im.crop(box)
    if grid:
        d = ImageDraw.Draw(im, "RGBA"); f = ImageFont.load_default(max(11, im.width // 70))
        step = 100 if im.width / s > 400 else 50 if im.width / s > 150 else 10
        for v in range(0, 100001, step):
            q = (v - x0) * s
            if 0 <= q < im.width:
                d.line([(q, 0), (q, im.height)], (255, 255, 255, 110)); d.text((q + 3, 2), str(v), "white", f, stroke_width=2, stroke_fill="black")
            q = (v - y0) * s
            if 0 <= q < im.height:
                d.line([(0, q), (im.width, q)], (255, 255, 255, 110)); d.text((3, q + 2), str(v), "white", f, stroke_width=2, stroke_fill="black")
    return im


def timelapse(doc, out, width, seconds):
    if not shutil.which("ffmpeg"):
        raise PaintError("a film needs ffmpeg, which isn't installed")
    w = width // 2 * 2; h = round(w * doc["size"][1] / doc["size"][0]) // 2 * 2
    n = sum(1 + TICKS * (o["op"] in ("study", "portrait")) for o in doc["ops"])
    if not n:
        raise PaintError("nothing is painted yet")
    enc = subprocess.Popen(["ffmpeg", "-v", "error", "-y", "-f", "rawvideo", "-pix_fmt", "rgb24", "-s", f"{w}x{h}", "-r", f"{max(1, n / seconds):.4f}", "-i", "-",
                            "-vf", "fps=30,tpad=stop_mode=clone:stop_duration=2", "-pix_fmt", "yuv420p", "-crf", "17", "-movflags", "+faststart", out], stdin=subprocess.PIPE)
    try:
        render(doc, w, each=lambda i, o, p: enc.stdin.write(p.c.image().resize((w, h)).tobytes()))
    except BrokenPipeError:
        pass
    finally:
        enc.stdin.close(); code = enc.wait()
    if code:
        raise PaintError("ffmpeg could not write the film")


def brush_chart():
    ops = [{"op": "gradient", "colors": ["#f1ece2", "#f1ece2"], "layer": "a"}]
    for i, b in enumerate(BRUSHES):
        y = 60 + i * 105
        ops += [{"op": "stroke", "points": [[190, y + 12], [360, y - 14], [540, y + 8]], "brush": b, "size": 62 if b != "liner" else 14, "color": "near", "layer": "a"},
                {"op": "stroke", "points": [[600, y + 10], [700, y - 10], [800, y]], "brush": b, "size": 26 if b != "liner" else 6, "color": "grass", "layer": "a"},
                {"op": "stroke", "points": [[900, y]], "brush": b, "size": 70, "color": "accent", "layer": "a", "taper": [0, 0]}]
    im = render({"size": [1200, round(1.2 * (20 + 105 * len(BRUSHES)))], "ops": ops}).c.image()
    d = ImageDraw.Draw(im); f = ImageFont.load_default(26)
    for i, b in enumerate(BRUSHES):
        d.text((36, (45 + i * 105) * 1.2), b, "#333333", f)
    return im


def main(argv=None):
    a = argparse.ArgumentParser(prog="plein", description=__doc__, epilog="Agents: run `plein guide` first.")
    a.add_argument("--version", action="version", version=__version__)
    sub = a.add_subparsers(dest="cmd", required=True, metavar="command")
    c = sub.add_parser("guide", help="how to paint with this, for an agent"); c.add_argument("topic", nargs="?", help="one operation")
    c = sub.add_parser("new", help="start a painting from a scene, or blank")
    c.add_argument("file"); c.add_argument("--like", help="start from a reference, by name, instead of a scene"); c.add_argument("--scene", default="valley", choices=[*SCENES, "blank"]); c.add_argument("--mood", default="day", choices=list(MOODS))
    c.add_argument("--size", default="1200x1800"); c.add_argument("--seed", type=int, default=1); c.add_argument("--force", action="store_true", help="replace the file")
    c = sub.add_parser("references", help="finished looks to choose from; give a file name to save them on one page"); c.add_argument("out", nargs="?")
    c = sub.add_parser("study", help="start a painting from a reference picture"); c.add_argument("image"); c.add_argument("file")
    c.add_argument("--focus", action="append", default=[], help="x,y,radius of a face or hand, in canvas units; may be repeated"); c.add_argument("--size"); c.add_argument("--detail", type=float, default=.6)
    c.add_argument("--loose", type=float, default=.5); c.add_argument("--seed", type=int, default=1); c.add_argument("--force", action="store_true", help="replace the file")
    c = sub.add_parser("add", help="add operations (JSON as an argument or on stdin)")
    c.add_argument("file"); c.add_argument("ops", nargs="?", default="-"); c.add_argument("--at", type=int, help="insert before this operation")
    c = sub.add_parser("list", help="the operations, numbered"); c.add_argument("file")
    c = sub.add_parser("undo", help="remove the last operations"); c.add_argument("file"); c.add_argument("count", nargs="?", type=int, default=1)
    c = sub.add_parser("check", help="find mistakes without painting"); c.add_argument("file")
    c = sub.add_parser("look", help="a quick picture for checking the work")
    c.add_argument("file"); c.add_argument("out"); c.add_argument("--width", type=int, default=900); c.add_argument("--grid", action="store_true", help="draw coordinates over it")
    c.add_argument("--crop", help="x0,y0,x1,y1 in canvas units"); c.add_argument("--upto", type=int, help="only the first N operations"); c.add_argument("--layer", help="one layer alone")
    c = sub.add_parser("render", help="the finished picture"); c.add_argument("file"); c.add_argument("out"); c.add_argument("--width", type=int, help="default: the size of the painting")
    c = sub.add_parser("timelapse", help="a film of it being painted"); c.add_argument("file"); c.add_argument("out"); c.add_argument("--width", type=int, default=1080); c.add_argument("--seconds", type=float, default=20)
    c = sub.add_parser("brushes", help="a picture of all brushes"); c.add_argument("out")
    sub.add_parser("mcp", help="serve the tools to an agent over MCP (stdio)")
    o = a.parse_args(argv)
    try:
        if getattr(o, "width", None) is not None and not 16 <= o.width <= 8000:
            raise PaintError("width must be 16 to 8000")
        run(o)
    except (PaintError, OSError) as e:
        print(f"plein: {e}", file=sys.stderr); sys.exit(1)
    except ValueError as e:
        print(f"plein: {e}", file=sys.stderr); sys.exit(1)


def valid(doc):
    bad = check(doc)
    if bad:
        raise PaintError("\n".join(bad))
    return doc


def add(doc, ops, at=None):
    ops = ops if isinstance(ops, list) else [ops]
    at = len(doc["ops"]) if at is None else max(0, min(at, len(doc["ops"])))
    if at < len(doc["ops"]):                  # keep the chance in later strokes as it was
        for i, x in enumerate(doc["ops"]):
            x.setdefault("seed", i)
        used = max(x["seed"] for x in doc["ops"]) + 1
        ops = [{**x, "seed": x.get("seed", used + i)} if isinstance(x, dict) else x for i, x in enumerate(ops)]
    doc["ops"][at:at] = ops
    return valid(doc)


def listing(doc):
    out = [f"{doc.get('title', '')}  {doc['size'][0]}x{doc['size'][1]}  canvas units: 1000 x {1000 * doc['size'][1] / doc['size'][0]:.0f}  mood: {doc.get('mood', 'day')}",
           "layers, back to front: " + ", ".join(doc.get("layers", []))]
    for i, x in enumerate(doc["ops"]):
        out.append(f"{i:4} {x.get('layer', 'main'):<12} {x['op']:<10} {x.get('note', '')}")
    return "\n".join(out)


def run(o):
    if o.cmd == "guide":
        print(guide(o.topic))
    elif o.cmd == "mcp":
        from .mcp import serve
        serve()
    elif o.cmd == "references":
        print(reference_text())
        if o.out:
            reference_sheet().save(o.out); print(o.out)
    elif o.cmd == "brushes":
        brush_chart().save(o.out); print(o.out)
    elif o.cmd == "study":
        if os.path.exists(o.file) and not o.force:
            raise PaintError(f"{o.file} exists already. Use another name, or --force to replace it")
        focus = [[float(v) for v in f.split(",")] for f in o.focus]
        if any(len(f) != 3 for f in focus):
            raise PaintError("focus is x,y,radius")
        doc = new_study(o.image, parse_size(o.size) if o.size else None, focus, o.detail, o.loose, o.seed)
        save(doc, o.file); print(f"{o.file}: canvas 1000 x {1000 * doc['size'][1] / doc['size'][0]:.0f}" + ("" if focus else ". Look at it with --grid, then put `focus` on faces and hands"))
    elif o.cmd == "new":
        if os.path.exists(o.file) and not o.force:
            raise PaintError(f"{o.file} exists already. Use another name, or --force to replace it")
        doc = valid(load(reference_path(o.like, "json"))) if o.like else new(o.scene, parse_size(o.size), o.mood, o.seed)
        save(doc, o.file); print(f"{o.file}: {len(doc['ops'])} operations, canvas 1000 x {1000 * doc['size'][1] / doc['size'][0]:.0f}")
    else:
        doc = valid(load(o.file)); doc.setdefault("ops", [])
        if o.cmd == "check":
            print(f"fine: {len(doc['ops'])} operations")
        elif o.cmd == "list":
            print(listing(doc))
        elif o.cmd == "undo":
            n = max(0, min(o.count, len(doc["ops"]))); doc["ops"] = doc["ops"][:len(doc["ops"]) - n]
            save(doc, o.file); print(f"removed {n}, {len(doc['ops'])} left")
        elif o.cmd == "add":
            text = sys.stdin.read() if o.ops == "-" else o.ops
            try:
                ops = json.loads(text)
            except json.JSONDecodeError as e:
                raise PaintError(f"the operations are not valid JSON: {e}") from None
            add(doc, ops, o.at); save(doc, o.file); print(f"{len(doc['ops'])} operations")
        elif o.cmd == "look":
            crop = None
            if o.crop:
                crop = [float(v) for v in o.crop.split(",")]
                if len(crop) != 4:
                    raise PaintError("crop is x0,y0,x1,y1")
            look(doc, o.width, o.upto, o.grid, crop, o.layer).save(o.out); print(o.out)
        elif o.cmd == "render":
            render(doc, o.width).c.image().save(o.out, quality=95); print(o.out)
        elif o.cmd == "timelapse":
            timelapse(doc, o.out, o.width, o.seconds); print(o.out)
