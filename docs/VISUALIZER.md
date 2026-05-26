# Visualizer Guide

## Entry Points

Top-level files are intentionally visible:

```text
visualizer/replay_viewer.html
visualizer/replay_theater.html
visualizer/versus_arena.html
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
```
