# TetrisAiLab

A unified Tetris AI experiment lab for comparing two learning paths on the
same reproducible environment:

- `nn/`: DQN neural-network training from environment rewards.
- `agents/heuristic_hl.py`: the current Heuristic Learning policy maintained
  by a coding agent through tests, replay analysis, failure mining, and
  `docs/HL_MEMORY.md`.

The project is an experiment harness with replay visualizers, not a polished
game UI.

## Quick Start

Run from the repository root:

```powershell
python scripts/quick_check.py
```

Run tests only:

```powershell
pytest
```

Evaluate the current HL agent and save a replay:

```powershell
python experiments/run_eval.py --agent heuristic_hl --episodes 3 --seed 0 --max-steps 500 --save-replay
```

## Train The Neural Network

Train a DQN run from the terminal:

```powershell
python experiments/train_nn_and_replay.py --run-id nn_dqn_001 --total-steps 50000 --seed 0 --eval-episodes 8 --max-steps 500 --save-replay
```

Outputs are written under `artifacts/nn_runs/<run_id>/`:

- `config.json`
- `train_metrics.jsonl`
- `eval_summary.csv`
- `eval_trials.jsonl`
- `checkpoints/best.pt`
- `checkpoints/latest.pt`
- `replays/` when `--save-replay` is used

Evaluate a trained NN checkpoint through the unified evaluator:

```powershell
python experiments/run_eval.py --agent nn --checkpoint artifacts/nn_runs/nn_dqn_001/checkpoints/best.pt --episodes 8 --seed 0 --max-steps 500 --save-replay
```

The NN baseline is independent from the HL cycle. NN code must not import HL
memory, HL generated data, or hand-tuned HL weights.

## Start HL Learning With An Agent

When using opencode or another coding agent, tell it: `开始学习`.

The agent should read `AGENTS.md` first, then follow the HL cycle:

1. Read `docs/AGENT_HANDOFF.md`, `docs/HL_MEMORY.md`, and `docs/FAILURE_TAXONOMY.md`.
2. Run tests.
3. Evaluate `heuristic_hl` before changes and save replays.
4. Mine replay failures with `analysis/failure_miner.py`.
5. Make one focused improvement to `agents/heuristic_hl.py`.
6. Add or update regression tests.
7. Re-evaluate on dev and holdout seeds.
8. Accept only evidence-backed improvements and update `docs/HL_MEMORY.md`.

Helper command:

```powershell
python experiments/run_hl_cycle.py --episodes 50 --seed 0 --holdout-seed 10000 --max-pieces 2000 --run-name hl_cycle_001
```

## Agents

Registered evaluator names:

- `random`: random legal-action sanity baseline.
- `heuristic_v0`: fixed hand-written baseline; do not modify during HL cycles.
- `heuristic_hl`: current accepted HL policy, defaulting to the integrated
  DeepSeek cycle-007 two-step lookahead strategy.
- `heuristic_hl_seed`: original seeded random HL policy for clean restarts and
  model-to-model comparisons.
- `heuristic_hl_hole_avoidance`: GLM hole-avoidance experiment kept for
  historical comparison.
- `nn`: trained DQN checkpoint, requires `--checkpoint`.

Compare non-NN agents on one seed:

```powershell
python experiments/compare_one_seed.py --agents random heuristic_v0 heuristic_hl heuristic_hl_seed heuristic_hl_hole_avoidance --seed 42 --max-steps 500 --save-replay
```

## Visualizers

Open a replay theater:

```powershell
python visualizer/open_replay_viewer.py artifacts/replays/<run>/<replay>.json
```

Open the versus arena:

```powershell
python visualizer/open_versus_arena.py
```

Play a replay in the terminal:

```powershell
python visualizer/play_replay.py artifacts/replays/<run>/<replay>.json --fps 5
```

## Project Layout

```text
tetris_env/           Stable board rules, action encoding, replay
agents/               Random, fixed, HL, historical HL, and NN agents
nn/                   DQN encoder, model, trainer, replay buffer
experiments/          Evaluation, comparison, HL cycle, NN training
analysis/             Risk metrics and replay failure mining
tests/                Regression and smoke tests
docs/                 Interface, runbook, architecture, HL memory
visualizer/           Terminal and browser replay viewers
artifacts/            Generated runs, replays, and checkpoints
```

## Stable Rules

- Board: `20 x 10`
- Piece sequence: seeded 7-bag
- Observation includes `current_piece` and `next_piece`
- No hold
- Actions are landing actions: `action_id = rotation * 10 + x`
- Illegal actions are detectable and terminate the episode when submitted
- Stable core rules live in `tetris_env/` and should not be changed during
  normal HL iteration

See `docs/INTERFACE.md`, `docs/ARCHITECTURE.md`, `docs/RUNBOOK.md`, and
`docs/VISUALIZER.md` for details.
