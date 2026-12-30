---
name: plein
description: Paint landscapes with real brush strokes using plein (MCP server "plein", or its command bin/plein). Use whenever the user asks for a painting, landscape art, scenery, a painted wallpaper or background, mountains, valleys, hills, lakes, deserts, sci-fi or fantasy scenery, a painted copy of an old master or a photo, a film of a picture being painted, or another version of an earlier painting, even if they don't say plein. Not for charts, logos, icons, UI or photo editing.
---

# Painting with plein

Use the plein tools. Don't write scripts that generate operations, and don't draw land from raw shapes.

1. **Tools.** Use the tools of the MCP server `plein` (load them first if your client defers tools). If there are none, use the
   command: `bin/plein` in the plein folder. This skill lies in `skills/plein` of that folder, so follow the link if it is
   one (`readlink -f`), and go up two levels. Not found? Ask the user where plein is, or offer to get it:
   https://github.com/Najeer-k11/plein. Ask before you change their settings.
2. **What is wanted.** Subject or mood given: start, and choose the rest yourself. User unsure, or "something nice" / "another
   style": call `references`, show the page, and ask which number is closest.
3. **Paint.** `guide` once per session. Then `new_painting` (`like` a reference, a `scene`, or `blank`), then `paint` with the land
   pieces: mountain, range, slope, cliff, ground, hill, ledge, with clouds, mist and stream. A few operations at a time.
   Look at every result, fix the largest fault, 3 to 6 rounds.
4. **Deliver.** `export` where the user keeps pictures, at the size they need (width 3840 for 4K), and keep the `.json`
   beside it, so that it can be changed later. Never replace an existing file. 4K takes 1 to 2 minutes; don't send the
   call twice. Look at the finished picture before you say it is done.

## Good results
- Broad, visible brush marks that follow the slopes, bold light against shade, misty distance.
- One clear focus, light from one side, a calm area somewhere.
- Vary it: another subject, layout and mood than last time, unless they ask for the same.
- When they dislike something, find out if it is the texture, light, colours or layout, and change that.
- `portrait` is unfinished: don't offer it. A small traveller seen from behind gives scale.
- Original compositions. Don't rebuild one living artist's picture.

More, with a complete example and the usual mistakes: `AGENTS.md` in the plein folder.
