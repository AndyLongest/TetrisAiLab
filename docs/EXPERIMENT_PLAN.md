# Experiment Plan

## Agents

`random_agent` is the lowest sanity baseline. It samples uniformly from legal landing actions and verifies that the environment, action masks, replay, and evaluation loop are wired correctly.

`heuristic_v0` is a fixed hand-written baseline. It performs one-step simulation for the current piece and scores the resulting board with static feature weights. It should not write HL memory and should not be modified by later HL self-improvement cycles.

`heuristic_hl` is the current accepted Heuristic Learning policy. In this
integrated repository it starts from the best imported HL result and future
coding-agent cycles should keep improving it using replay analysis, summaries,
tests, and `docs/HL_MEMORY.md`.

The original seeded random policy is preserved as `heuristic_hl_seed` for clean
restarts and model-to-model comparisons. The GLM hole-avoidance experiment is
preserved as `heuristic_hl_hole_avoidance` for historical comparison.

## Running Agents

```powershell
python experiments/run_eval.py --agent random --episodes 20 --seed 0 --save-replay
python experiments/run_eval.py --agent heuristic_v0 --episodes 20 --seed 0 --save-replay
python experiments/run_eval.py --agent heuristic_hl --episodes 20 --seed 0 --save-replay
python experiments/run_eval.py --agent heuristic_hl_seed --episodes 20 --seed 0 --save-replay
python experiments/run_eval.py --agent heuristic_hl_hole_avoidance --episodes 20 --seed 0 --save-replay
```

Summaries are written to `artifacts/runs/`. Replay files are written to `artifacts/replays/`.

## Soft-Failure Analysis

```powershell
# Mine failure events from replays
python analysis/failure_miner.py --replay-dir artifacts/replays/<run> --out artifacts/failures/failure_events.jsonl
```

## Challenge Suite

```powershell
# Run all challenge categories against heuristic_hl
python experiments/challenge_suite.py --agents heuristic_hl --categories all --max-pieces 2000 --save-replay
```

Categories: `normal_seeds`, `i_drought_seeds`, `s_z_stress_seeds`, `high_stack_seeds`, `hole_repair_seeds`, `well_preservation_seeds`, `holdout_seeds`

## HL Improvement Cycle

```powershell
# Run one full HL cycle (tests → eval → mine → improve → re-eval → accept/reject)
python experiments/run_hl_cycle.py --episodes 50 --seed 0 --holdout-seed 10000 --max-pieces 2000 --run-name hl_cycle_001
```

Each cycle:
1. Runs pytest
2. Evaluates heuristic_hl on dev seeds with replays
3. Mines failure events with failure_miner
4. Identifies top 3-5 most severe failure types
5. Reads HL memory and failure taxonomy
6. Applies a single-target improvement to `heuristic_hl.py`, starting from the random HL seed
7. Adds/updates regression test
8. Re-evaluates on dev + holdout seeds
9. Accepts patch only if score/lines stable AND risk improved
10. Updates HL_MEMORY.md

## Failure is NOT only death

The HL maintainer treats holes, covered holes, risk spikes, height spikes,
blocked wells, and structural failures as *soft failures* even when the agent
survives all pieces. The goal is to reduce risk_auc and structural failures
without degrading survival (lines / pieces / reward).

## Replay Playback

Terminal playback:

```powershell
python visualizer/play_replay.py artifacts/replays/<run>/<replay>.json --fps 5
```

Browser playback:

Open `visualizer/replay_viewer.html`, choose a replay JSON file, and use the play, pause, step, restart, and speed controls.

## Same Seed Comparison

```powershell
python experiments/compare_one_seed.py --agents random heuristic_v0 heuristic_hl heuristic_hl_seed heuristic_hl_hole_avoidance --seed 42 --save-replay
```

The comparison summary includes agent, seed, score, lines, pieces survived, done reason, and replay path.
