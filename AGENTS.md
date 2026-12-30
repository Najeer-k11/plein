# plein: instructions for agents

plein paints landscapes with brush strokes. You say what to paint, it paints, you look and improve.
**Use its tools. Don't write scripts, and don't draw land from raw shapes.** Everything below is there already.

## 1. Connect (once)
`/path/to/plein` below stands for the full path of the folder this file is in.

Is there a plein tool in your tool list (`references`, `new_painting`, `paint`, ...)? Then go to 2.
Otherwise the user can add the server and restart the agent. Ask before you change their settings.

Claude Code:

    claude mcp add --scope user plein -- /path/to/plein/bin/plein mcp

opencode, in `~/.config/opencode/opencode.json`:

    {"mcp": {"plein": {"type": "local", "enabled": true, "timeout": 180000,
      "command": ["/path/to/plein/bin/plein", "mcp"]}}}

Other agents:

    {"mcpServers": {"plein": {"command": "/path/to/plein/bin/plein", "args": ["mcp"]}}}

No MCP? The same things work as commands: `bin/plein guide` (table in 5).

## 2. Find out what is wanted
- The user named a subject, mood or style: start. Choose the rest yourself.
- **The user is unsure, or says "something nice", "like before", "another style":** call `references`,
  show them the page, and ask which number is closest. The pictures are in `references/`,
  one `.jpg` and its `.json` each. Ask once, with 2 or 3 suggestions, not a list of questions.
- They dislike a result: find out what (texture, light, colours, composition), compare with the
  reference they like, and change that. Don't start a different method.

## 3. Paint
1. `guide` once per session. `guide` with a topic explains one operation.
2. `new_painting`, one of:
   - `like: "snow-ranges"`: a reference as the start, then change it
   - `scene`: ranges, valley, hills, lake, with a `mood` and `seed`. Try 3 seeds. (ranges is best with mood alpine)
   - `scene: "blank"`: your own composition from land pieces
3. `paint`: 3 to 15 operations at a time. The picture comes back: look at it.
4. `look` with `grid` to place things, with `crop` to see a part closely.
5. Fix the largest fault, look again, 3 to 6 rounds. `remove` takes operations out by number.
6. `export` to the place the user wants (.png, width 3840 for 4K; .mp4 for a film of the painting).

### Which operation
| For | Use |
|---|---|
| Snow mountain, any big peak | `mountain` |
| Mountains far behind | `range`, or several `mountain` with haze .3 to .5 |
| Grassy or snowy cliff in the middle | `slope` |
| Dark wall framing one side | `cliff` |
| Flat valley, plain | `ground` |
| Rolling hills, snowfields, dunes | 3 or 4 `hill`, back to front |
| Ground at our feet | `ledge` |
| River | `stream`, points zigzag, wider apart as they come near |
| Depth | `mist` between layers, and `haze` on far pieces |
| Snow or desert instead of grass | `surface: "snow"` or `"sand"` on any piece |
| Ship, house, bridge | `shape` for the outline, `hatch` with `inside: true` for its surface |
| Copy of an old painting, or from a photo | `new_study` with the picture file, `focus` on what matters |

### A whole landscape in one `paint` call (16:9)

    [{"op":"gradient","layer":"sky","colors":["sky_top","sky_low"],"to":300},
     {"op":"clouds","layer":"clouds","at":[610,200],"width":460},
     {"op":"range","layer":"far","base":330,"height":190},
     {"op":"mountain","layer":"peak","at":[560,120],"width":420,"base":345,"haze":0.35},
     {"op":"mist","layer":"mist","at":[520,335],"size":45,"flat":8,"color":"mist","opacity":0.7},
     {"op":"slope","layer":"slope","at":[250,190],"width":420,"base":350,"haze":0.1},
     {"op":"ground","layer":"ground","horizon":350},
     {"op":"cliff","layer":"near","side":"right","top":90,"base":385,"reach":270},
     {"op":"ledge","layer":"ledge","top":495},
     {"op":"figure","layer":"life","at":[800,492],"height":36}]

## 4. What agents trip over
- **Coordinates:** x is 0 to 1000, y goes down from 0 to 1000 * height / width. So 562 at 16:9, 1500 at 1200x1800.
  Not pixels. The heights above are for 16:9.
- **Layers** stack in the order they first appear, or as in the file's `layers`. Paint back to front.
- **One layer per land piece.** `inside: true` paints on everything already on that layer.
- **Sun:** 1 is from the right, -1 from the left. The same for all pieces.
- **`surface`** is what grows on a piece. **`cover`** in `hatch` is how dense the strokes are.
- **Colours:** names from the mood, "#rrggbb", or mixes like "grass+mist:0.3".
- **Existing files are never replaced.** Take a new name.
- **It takes time:** about 5 to 20 seconds a look, 1 to 2 minutes for 4K, up to a minute for a study. If your
  client gives up, raise its timeout; don't send the same call again while one is running.
- **Errors** say what is wrong and what is allowed. Nothing was saved then: correct it and send all of it again.
- **`bin/plein` needs** Python 3.10 or newer with numpy, scipy and Pillow: `pip install numpy scipy pillow`.
- `portrait` (invented faces) is unfinished. Don't offer it. plein is for landscapes.
- Never hand over a picture you haven't looked at. Paint original compositions; don't sign as another artist.

## 5. The same as commands
| MCP tool | Command (`bin/plein ...`) |
|---|---|
| guide | `guide`, `guide mountain` |
| references | `references page.png` |
| new_painting | `new p.json --like NAME` or `--scene ranges --mood alpine --seed 5 --size 1920x1080` |
| new_study | `study picture.jpg p.json --focus x,y,radius` |
| paint | `add p.json < ops.json` |
| look | `look p.json look.png --grid --crop x0,y0,x1,y1`, then open the image |
| list_operations | `list p.json` |
| remove | `undo p.json 1`, or edit the file: one operation per line |
| export | `render p.json out.png --width 3840`, `timelapse p.json film.mp4` |

## 6. Keep it growing
- `skills/plein/SKILL.md` is the short version of this file, as an installable skill. Keep the two in step.
- A painting the user loves can become a reference, if they agree: put `NAME.json` and `NAME.jpg` (1920 wide) in
  `references/` and add a line to `references/index.json`.
- Code: `src/plein/`. ops.py operations, scenes.py land pieces and scenes, brushes.py, engine.py, study.py,
  moods.py, guide.py, cli.py, mcp.py. A new operation needs a sample in `tests/test_plein.py`;
  run `python3 tests/test_plein.py` (about 2 minutes).
