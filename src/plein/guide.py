from .brushes import BRUSHES
from .moods import K, MOODS
from .ops import OPS, PaintError

TEXT = """# Painting with plein

You paint by writing operations into a JSON file; plein turns them into brush strokes.
Nothing needs talent or a tablet. It needs you to LOOK at the picture after each step.

## Quickest way to a good painting
  plein references refs.png            a page of finished looks: let an unsure user choose
  plein new p.json --like gorge-dawn   start from one of them, or
  plein new p.json --scene {scenes} --mood day --seed 3 --size 1920x1080
  plein look p.json look.png           then open look.png and judge it
Try several seeds, choose the best, then change it: move things, add your own subject,
remove what is weak. A scene is a start. What was asked for decides the picture.

## Own compositions: build with land pieces
mountain, range, slope, cliff, ground, hill, ledge are painted with many brush strokes each, light and
shadow included. Always use them for land. Raw shape + hatch is for things that have no piece
(ships, houses, bridges). Give every piece its own layer. This is a complete landscape:
  gradient sky -> clouds -> range (base 330) -> mountain or slope (base 345, haze .35 far, .1 near)
  -> mist (flat 8, opacity .6) -> ground (horizon 345) or 3 hills -> stream -> cliff at one side
  -> ledge (top 490) -> one figure, a few birds
Those heights fit 16:9 (canvas 562 high); for 1200x1800 (1500 high) multiply heights by about 2.6.
`base` of all pieces on one plain should match the horizon within 15. `surface`: grass, snow or sand.
Keep `sun` pointing the same way everywhere.

## The canvas
x runs 0 to 1000, left to right. y runs down from 0; the bottom is 1000 * height / width
(1500 for 1200x1800, 562 for 16:9). Brush sizes use the same units. The picture is the same
at every resolution. Points off the canvas are fine, and strokes should often run off it.
{{"size": [1200, 1800], "mood": "day", "seed": 1, "layers": ["sky", "far", ...], "ops": [...]}}
`layers` go from back to front. An operation says its `layer`; "inside": true paints only where
that layer already has paint. That is the main trick: one flat shape, then light inside it.
Each operation may also have a `note` for people, and a `seed` that fixes its chance.

## The method, in order
1. Sky: a gradient, deeper at the top and pale at the horizon.
2. Ground: a middle tone, then long flat strokes with `perspective`. Shadow in bands, sun between.
3. Block in: flat silhouettes, one layer each. Far is pale and blue, near is dark. Vary them:
   one large, one medium, one small, never evenly spaced. Judge the picture here, before detail:
   it must already read as a landscape in 4 or 5 flat tones.
4. Light: choose the sun's side and keep to it. Sunlit grass goes `inside` the shape on that side,
   first as a ragged `shape`, then a `hatch` along the form with `flow`. Leave large shadows alone.
5. Rock: `hatch` with `flat` down the face, colours close to the base; then a few `dry` marks.
6. Mist between layers, at the foot of mountains. This makes the distance.
7. Clouds behind the mountains, with one main heap and a few small ones.
8. Bushes in front, dark, with a little light on top.
9. Accents last and few: waterfall, water trail, birds, one figure in the accent colour.

## Looking
  plein look p.json look.png --grid                 coordinates, for placing things
  plein look p.json look.png --crop 300,600,700,900 a part up close
  plein look p.json look.png --upto 40              how it stood after 40 operations
Ask: is there one clear focus? Does the light come from one side? Are far things paler? Are
edges broken, not cut out? Is there a calm area? Fix the largest fault first, then look again.

## What agents trip over
- These tools do everything: no scripts needed. Build land from the land pieces, not from raw shapes.
- If the user is unsure, show the references and ask which is closest.
- Coordinates are canvas units, not pixels.
- One layer per land piece: `inside` paints on everything already on its layer.
- `surface` is what grows on a piece; `cover` in hatch is how dense the strokes are.
- After an error nothing was saved: correct it and send all of it again.
- 4K takes 1 to 2 minutes. Don't send a call again while it is running.
- `portrait` is unfinished: don't offer it.

## Common faults
- Looks like confetti: strokes too short, colours too far apart. Longer strokes, `cover` 1.2 or more.
- Looks flat: too little difference between layers. Mix distant colours with mist: "grass+mist:0.4".
- Looks cut out: use `rough` on rock, `edge` on grass, and let strokes overshoot.
- Too busy: remove operations. Detail belongs near the focus.

## Colours
A name from the mood, "#rrggbb", or a mix: "grass+mist:0.3" is grass with 30% mist.
Lists are picked from by chance. Use names: then changing `mood` repaints everything.
Names: {names}
Moods: {moods}   ("palette": {{"accent": "#ff8800"}} in the file overrides or adds names)

## Brushes
{brushes}

## Operations   (*needed; every one also takes layer, inside, note, seed)
{ops}

## Commands
new, study, references, add, list, undo, check, look, render, timelapse, brushes, guide, mcp.
  echo '[{{"op":"birds","at":[400,300],"layer":"life"}}]' | plein add p.json
  plein render p.json final.png --width 3000
  plein timelapse p.json film.mp4 --seconds 20
Paint your own compositions. Learn from how painters work, but don't copy one artist's picture.
"""


def one(n):
    d = OPS[n]
    return f"{n}: {d['doc']}\n    " + ", ".join([k + "*" for k in d["need"]] + d["may"])


def guide(topic=None):
    if topic:
        if topic not in OPS:
            raise PaintError(f"no operation '{topic}'. Operations: {', '.join(OPS)}")
        return one(topic)
    from .scenes import SCENES
    return TEXT.format(scenes="|".join(SCENES), names=", ".join(K), moods=", ".join(MOODS),
                       brushes="\n".join(f"{k}: {v['use']}" for k, v in BRUSHES.items()), ops="\n".join(one(n) for n in OPS))
