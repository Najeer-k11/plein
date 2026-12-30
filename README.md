# plein

Landscape painting with real brush strokes, for AI agents. No tablet and no window:
an agent says what to paint, plein paints it stroke by stroke, and the agent looks
at the picture and improves it. It works over MCP and as plain commands.

![Snow ranges](references/snow-ranges.jpg)

| | |
|---|---|
| ![Gorge at dawn](references/gorge-dawn.jpg) | ![Storm over the moor](references/storm-moor.jpg) |

## Get it

    git clone https://github.com/Najeer-k11/plein

It needs Python 3.10 or newer with numpy, scipy and Pillow, and ffmpeg for films:

    pip install numpy scipy pillow

## Connect an agent

Use the full path of your copy. Claude Code:

    claude mcp add --scope user plein -- /path/to/plein/bin/plein mcp

opencode, in `opencode.json`:

    {"mcp": {"plein": {"type": "local", "enabled": true, "timeout": 180000,
      "command": ["/path/to/plein/bin/plein", "mcp"]}}}

Most others:

    {"mcpServers": {"plein": {"command": "/path/to/plein/bin/plein", "args": ["mcp"]}}}

Then ask: *"Paint me a misty valley at dawn with plein."* Not sure what you want?
*"Show me the plein references."* An agent without MCP can run `bin/plein guide` and go on from there.

| Tool | What it does |
|---|---|
| `guide` | the method, and every operation, brush and colour |
| `references` | finished looks to choose from |
| `new_painting` | starts from a reference, a scene or a blank canvas |
| `new_study` | paints from a picture file |
| `paint` | adds operations and shows the result |
| `look` | shows it, with a grid or up close |
| `list_operations`, `remove` | for changing it |
| `export` | PNG, JPG or WebP up to 8000 pixels, or an MP4 of it being painted |

### The skill

`skills/plein` teaches an agent when to use plein and how to work with it. For Claude Code, link it:

    mkdir -p ~/.claude/skills
    ln -s /path/to/plein/skills/plein ~/.claude/skills/plein

Then restart, and ask for a painting or type `/plein`. Other agents that read `SKILL.md` files can use the
same folder. To teach it your own taste, copy the folder instead of linking it, and edit the copy.

## By hand

    bin/plein references page.png
    bin/plein new p.json --like gorge-dawn
    bin/plein new q.json --scene ranges --mood alpine --seed 5 --size 1920x1080
    bin/plein look q.json look.png --grid
    bin/plein render q.json final.png --width 3840
    bin/plein timelapse q.json film.mp4

Scenes: ranges, valley, hills, lake, blank. Moods: day, dawn, dusk, night, autumn, winter,
alpine, storm, desert. Every seed is another picture. A painting is a small JSON file with one
operation per line.

![The brushes](docs/brushes.png)

Tests: `python3 tests/test_plein.py`

Two of the references are Star Wars fan art, for personal use.

MIT license, see [LICENSE](LICENSE).
