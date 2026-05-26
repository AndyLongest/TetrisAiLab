# Agent Handoff

This is the first file a new coding agent should read.

## Mission

`TetrisAiLab` is a reproducible Tetris experiment harness. It compares:

- `random`: lowest sanity baseline.
- `heuristic_v0`: fixed hand-written baseline. Do not improve it during HL cycles.
- `heuristic_hl`: current accepted Heuristic Learning policy. It is the only policy a coding agent should improve during HL cycles.
- `heuristic_hl_seed`: original seeded random HL policy kept for clean restarts and comparisons.
- `heuristic_hl_hole_avoidance`: historical GLM hole-avoidance experiment kept for comparison.
- `nn`: DQN checkpoint agent used for neural-network evaluations.

The visualizers are for demonstration and analysis. They must not change environment rules or agent behavior.

## Read Next

1. `README.md` for commands and entry points.
2. `AGENTS.md` if the user says `开始学习`.
3. `docs/INTERFACE.md` for obs/action/reward/replay contracts.
4. `docs/ARCHITECTURE.md` for module boundaries.
5. `docs/RUNBOOK.md` for safe development workflow.
6. `docs/VISUALIZER.md` before changing browser demos.
7. `docs/HL_MEMORY.md` before touching `agents/heuristic_hl.py`.

## Non-Negotiable Boundaries

- Do not modify `tetris_env/core.py` game rules unless a test proves a rules bug.
- Do not let NN code import HL agents, HL memory, HL generated data, or HL feature weights.
- Do not modify `agents/heuristic_v0.py` as part of HL improvement cycles.
- Do not modify historical comparison agents as part of normal HL cycles.
- Replay and visualizer code may observe state, but must not alter environment outcomes.
- Keep replay format version `2` compatible with existing `visualizer` pages.

## Fast Confidence Check

```powershell
python scripts/quick_check.py
```

This runs tests plus small smoke evaluations and writes short-lived artifacts under `artifacts/runs/` and `artifacts/replays/`.

## Common Tasks

Add an agent:

1. Implement `agents/<name>.py` with `act(obs, legal_actions)`.
2. Return `action` or `(action, decision_info)`.
3. Register it in `experiments/run_eval.py`.
4. Add tests that it returns legal actions.

Improve HL:

1. Find weak seeds from replay or summary.
2. Add a regression test or scripted comparison.
3. Change only HL-owned code.
4. Record durable lesson in `docs/HL_MEMORY.md`.

Train NN:

1. Use `experiments/train_nn_and_replay.py`.
2. Save checkpoints under `artifacts/nn_runs/<run_id>/`.
3. Evaluate checkpoints with `experiments/run_eval.py --agent nn --checkpoint <path>`.

Change visualization:

1. Prefer editing `visualizer/assets/js/` and `visualizer/assets/css/`.
2. Keep top-level HTML files as primary entry points.
3. Run `node --check` on changed JS.
4. Open the relevant local viewer and verify it loads.
