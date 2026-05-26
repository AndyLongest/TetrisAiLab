# Runbook

## Setup Assumptions

The project uses Python plus `pytest`; NN training and NN agent evaluation
require PyTorch.

Run commands from the repository root:

```powershell
E:\Built\TetrisAiLab
```

## Test

```powershell
pytest
```

Also check browser JavaScript syntax after visualizer changes:

```powershell
node --check visualizer/assets/js/replay_theater.js
node --check visualizer/assets/js/replay_viewer.js
node --check visualizer/assets/js/versus_arena.js
node --check visualizer/assets/js/evolution_tree.js
```

Run everything lightweight:

```powershell
python scripts/quick_check.py
```

## Evaluate Agents

```powershell
python experiments/run_eval.py --agent random --episodes 20 --seed 0 --save-replay
python experiments/run_eval.py --agent heuristic_v0 --episodes 20 --seed 0 --save-replay
python experiments/run_eval.py --agent heuristic_hl --episodes 20 --seed 0 --save-replay
```

Evaluate a trained NN checkpoint:

```powershell
python experiments/run_eval.py --agent nn --checkpoint artifacts/nn_runs/<run_id>/checkpoints/best.pt --episodes 8 --seed 0 --save-replay
```

Summaries go to `artifacts/runs/`.
Replay JSON files go to `artifacts/replays/` unless `--replay-dir` is specified.

## Compare One Seed

```powershell
python experiments/compare_one_seed.py --agents random heuristic_v0 heuristic_hl heuristic_hl_seed heuristic_hl_hole_avoidance --seed 42 --save-replay
```

Use this before and after HL edits to detect obvious regressions.

## Open Visualizers

Single replay theater:

```powershell
python visualizer/open_replay_viewer.py artifacts/replays/<run>/<replay>.json
```

Versus arena:

```powershell
python visualizer/open_versus_arena.py
```

Evolution tree:

```powershell
python visualizer/open_evolution_tree.py artifacts/replays/evolution/evolution_tree.json
```

Terminal replay:

```powershell
python visualizer/play_replay.py artifacts/replays/<run>/<replay>.json --fps 5
```

## Before Finalizing A Change

1. Run `pytest`.
2. Run `node --check` if visualizer JS changed.
3. Run a small replay save command if eval/replay changed:

```powershell
python experiments/run_eval.py --agent heuristic_hl --episodes 1 --seed 0 --save-replay --max-steps 50
```

4. Mention any generated artifact paths in the final report.
