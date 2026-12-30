"""The same tools over MCP: JSON-RPC, one message per line on stdin and stdout."""
import base64
import io
import json
import os
import sys

from . import __version__
from .guide import guide
from .moods import MOODS
from .ops import render
from .scenes import SCENES

S, I, B = {"type": "string"}, {"type": "integer"}, {"type": "boolean"}
FILE = {"type": "string", "description": "absolute path of the painting, a .json file"}


def tool(name, desc, props, need):
    return {"name": name, "description": desc, "inputSchema": {"type": "object", "properties": props, "required": need}}


TOOLS = [
    tool("guide", "How to paint with plein: landscapes, portraits, studies from pictures. Read this before the first painting. `topic`: one operation only.", {"topic": S}, []),
    tool("references", "Finished paintings to choose a look from. Without a name: all of them on one page. Show it to the user when they are not sure what they want, and ask which is closest. "
         "With a name: that picture and its operations, to learn from.", {"name": S}, []),
    tool("new_painting", "Starts a painting and shows it: from a ready `scene`, from `like` (the name of a reference), or blank. Never replaces a file.",
         {"file": FILE, "like": {"type": "string", "description": "name of a reference; scene, mood, seed and size are then ignored"}, "scene": {"type": "string", "enum": [*SCENES, "blank"]}, "mood": {"type": "string", "enum": list(MOODS)}, "seed": I, "width": I, "height": I}, ["file"]),
    tool("new_study", "Starts a painting from a reference picture (a local image file), and shows it. Use it to copy an old master such as the Mona Lisa, or to paint from a photo. "
         "`focus`: [[x, y, radius], ...] in canvas units (x 0-1000), the faces and hands that need the finest work. Never replaces a file.",
         {"file": FILE, "image": {"type": "string", "description": "absolute path of the picture"}, "focus": {"type": "array", "items": {"type": "array", "items": {"type": "number"}}},
          "detail": {"type": "number"}, "loose": {"type": "number"}, "seed": I}, ["file", "image"]),
    tool("paint", "Adds operations to a painting and shows the result. `at`: insert before that operation instead of at the end.",
         {"file": FILE, "ops": {"type": "array", "items": {"type": "object"}}, "at": I}, ["file", "ops"]),
    tool("look", "Shows the painting. `grid` draws coordinates; `crop` [x0,y0,x1,y1] shows a part up close; `upto` only the first N operations.",
         {"file": FILE, "grid": B, "crop": {"type": "array", "items": {"type": "number"}, "minItems": 4, "maxItems": 4}, "upto": I, "layer": S}, ["file"]),
    tool("list_operations", "The operations of a painting, numbered.", {"file": FILE}, ["file"]),
    tool("remove", "Removes operations by number.", {"file": FILE, "numbers": {"type": "array", "items": I}}, ["file", "numbers"]),
    tool("export", "Writes the finished picture (.png, .jpg, .webp) or a film of it being painted (.mp4).", {"file": FILE, "out": S, "width": I, "seconds": {"type": "number"}}, ["file", "out"]),
]


def text(s):
    return {"type": "text", "text": s}


def picture(im):
    b = io.BytesIO(); im.save(b, "JPEG", quality=88)
    return {"type": "image", "mimeType": "image/jpeg", "data": base64.b64encode(b.getvalue()).decode()}


def call(name, a):
    from . import cli
    if name == "guide":
        return [text(guide(a.get("topic")))]
    if name == "references":
        from PIL import Image
        n = a.get("name")
        if not n:
            return [text(cli.reference_text()), picture(cli.reference_sheet())]
        doc = cli.load(cli.reference_path(n, "json")); out = [text(cli.listing(doc))]
        if len(doc["ops"]) <= 40:
            out.append(text(cli.dump(doc)))
        with Image.open(cli.reference_path(n, "jpg")) as im:
            im.thumbnail((1000, 1000)); out.append(picture(im.convert("RGB")))
        return out
    if name in ("new_painting", "new_study"):
        if os.path.exists(a["file"]):
            raise cli.PaintError(f"{a['file']} exists already. Use another name")
        if name == "new_study":
            doc = cli.new_study(a["image"], None, a.get("focus", ()), a.get("detail", .6), a.get("loose", .5), a.get("seed", 1))
            im = cli.look(doc, 800); cli.save(doc, a["file"])
            return [text(cli.listing(doc)), picture(im)]
        if a.get("like"):
            doc = cli.valid(cli.load(cli.reference_path(a["like"], "json"))); im = cli.look(doc, 800); cli.save(doc, a["file"])
            return [text(cli.listing(doc)), picture(im)]
        size = cli.parse_size(f"{a.get('width', 1200)}x{a.get('height', 1800)}")
        doc = cli.valid(cli.new(a.get("scene", "valley"), size, a.get("mood", "day"), a.get("seed", 1)))
        cli.save(doc, a["file"])
        return [text(cli.listing(doc)), picture(cli.look(doc, 800))]
    doc = cli.valid(cli.load(a["file"])); doc.setdefault("ops", [])
    if name == "paint":
        cli.add(doc, a["ops"], a.get("at")); im = cli.look(doc, 800)      # saved only if it paints
        cli.save(doc, a["file"])
        return [text(f"{len(doc['ops'])} operations"), picture(im)]
    if name == "look":
        return [picture(cli.look(doc, 900, a.get("upto"), a.get("grid", False), a.get("crop"), a.get("layer")))]
    if name == "list_operations":
        return [text(cli.listing(doc))]
    if name == "remove":
        gone = set(a["numbers"])
        for i, o in enumerate(doc["ops"]):
            o.setdefault("seed", i)
        doc["ops"] = [o for i, o in enumerate(doc["ops"]) if i not in gone]
        cli.save(doc, a["file"])
        return [text(f"{len(doc['ops'])} operations left"), picture(cli.look(doc, 800))]
    if name == "export":
        w = a.get("width")
        if w is not None and not 16 <= w <= 8000:
            raise cli.PaintError("width must be 16 to 8000")
        if a["out"].lower().endswith(".mp4"):
            cli.timelapse(doc, a["out"], w or 1080, a.get("seconds", 20))
        else:
            render(doc, w).c.image().save(a["out"], quality=95)
        return [text(a["out"])]
    raise cli.PaintError(f"no tool '{name}'")


def serve():
    out = sys.stdout
    sys.stdout = sys.stderr                    # nothing else may write there

    def send(i, **k):
        out.write(json.dumps({"jsonrpc": "2.0", "id": i, **k}) + "\n"); out.flush()

    for line in sys.stdin:
        if not line.strip():
            continue
        try:
            m = json.loads(line)
        except json.JSONDecodeError:
            send(None, error={"code": -32700, "message": "not JSON"}); continue
        if not isinstance(m, dict) or "id" not in m:
            continue
        i, p = m["id"], m.get("params") or {}
        if m.get("method") == "initialize":
            send(i, result={"protocolVersion": p.get("protocolVersion", "2025-06-18"), "capabilities": {"tools": {}}, "serverInfo": {"name": "plein", "version": __version__},
                            "instructions": "Paints landscapes and studies from pictures with brush strokes. Order: `guide` once; if the user is unsure, `references` and let them choose; `new_painting`; then `paint` with a few operations at a time, looking at each result; `export` at the end. Use the land pieces (mountain, range, slope, cliff, ground, hill, ledge) rather than building land from raw shapes. Do not write scripts: these tools do everything."})
        elif m.get("method") == "ping":
            send(i, result={})
        elif m.get("method") == "tools/list":
            send(i, result={"tools": TOOLS})
        elif m.get("method") == "tools/call":
            try:
                send(i, result={"content": call(p.get("name"), p.get("arguments") or {})})
            except Exception as e:
                msg = f"missing argument {e}" if isinstance(e, KeyError) else str(e)
                send(i, result={"content": [text(msg)], "isError": True})
        else:
            send(i, error={"code": -32601, "message": "unknown method"})
