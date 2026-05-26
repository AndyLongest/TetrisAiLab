# Visualizer Guide

## Entry Points

Top-level files are intentionally visible:

```text
visualizer/replay_viewer.html
visualizer/replay_theater.html
visualizer/versus_arena.html
visualizer/evolution_tree.html
```

Supporting files are intentionally hidden under:

```text
visualizer/assets/css/
visualizer/assets/js/
```

## Replay Theater

`replay_theater.html` shows one replay with cinematic animation:

- current and next piece previews
- score, lines, step, action
- decision info
- visual gravity, rotation, lateral movement, and hard-drop-like acceleration

Open with:

```powershell
python visualizer/open_replay_viewer.py artifacts/replays/<run>/<replay>.json
```

## Versus Arena

`versus_arena.html` shows one to three windows:

- one window: centered fixed board
- two windows: equal split with center divider
- three windows: three equal columns
- each window can load a replay or switch to user mode
- only one user-controlled window is allowed

Open with:

```powershell
python visualizer/open_versus_arena.py
```

## Evolution Tree

`evolution_tree.html` shows a manifest-driven policy evolution tree:

- one random-policy root replay
- any number of branch trajectories, such as NN and HL variants
- each node as a miniature replay board
- column-by-column playback using the manifest interval
- a guide rectangle around the current column while previous columns continue playing

Open with:

```powershell
python visualizer/open_evolution_tree.py artifacts/replays/evolution/evolution_tree.json
```

The manifest uses version `1` and stores repo-relative replay paths. Browser
code reads replays only through the local server; it does not call agents,
train models, or modify saved replay JSON.

## Visualizer Rules

- Do not call agents from browser code.
- Do not change saved replay JSON in browser code.
- Keep replay playback deterministic for a given replay file.
- Use the same piece colors across Theater and Arena.
- If adding UI, keep it visible without scrolling at 1280x720 where practical.

## Checks

```powershell
node --check visualizer/assets/js/replay_theater.js
node --check visualizer/assets/js/replay_viewer.js
node --check visualizer/assets/js/versus_arena.js
node --check visualizer/assets/js/evolution_tree.js
```
