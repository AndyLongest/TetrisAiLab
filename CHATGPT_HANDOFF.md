# Tetris HL Lab - ChatGPT Handoff

## 1. Project Goal

This project is `tetris-hl-lab`, a reproducible Tetris experiment environment for comparing learning paradigms:

1. **NN baseline**: a future neural-network baseline trained from environment rewards.
2. **HL system**: Heuristic Learning, where a coding agent reads logs, replays, failure events, tests, summaries, and memory, then modifies heuristic-owned code to improve the policy.

The current focus is **HL**, not neural-network training.

The Tetris environment is stable:

- Board size: `20 x 10`
- Piece sequence: seeded, 7-bag style
- Observation includes board, current piece, next piece, and legal actions
- No hold
- Actions are landing actions, not low-level keypresses
- `action_id = rotation * 10 + x`
- Core environment rules should not be changed during HL iteration

## 2. Current Repository State

Current clean baseline path:

```text
E:\Built\TetrisHlLab
```

The repository was cleaned so that experiment artifacts from previous runs are removed. The important baseline change is:

```text
agents/heuristic_hl.py
```

`heuristic_hl` now starts as a **seeded uniform-random legal-action policy**.

This is intentional. The goal is to let different models start from the same weak random HL seed and independently improve it through HL cycles.

Current `heuristic_hl` behavior:

- Uses `random.Random(seed)`
- Samples uniformly from `legal_actions`
- Returns `(action, decision_info)`
- Has version:

```text
hl_seed_random_v0
```

The decision info contains:

```json
{
  "method": "heuristic_hl",
  "mode": "random_seed",
  "reason": "uniform random legal action; HL starts with no handcrafted heuristic knowledge",
  "selected_action": 0,
  "score_breakdown": {
    "legal_action_count": 34,
    "policy": "uniform_random"
  },
  "top_candidates": []
}
```

## 3. Important Agent Roles

There are three agents:

```text
agents/random_agent.py
agents/heuristic_v0.py
agents/heuristic_hl.py
```

Their roles are different:

- `random_agent`: sanity baseline. Do not improve it.
- `heuristic_v0`: fixed hand-written baseline. Do not modify it during HL cycles.
- `heuristic_hl`: HL-owned policy. This is the only agent that future HL cycles should improve.

Important boundary:

```text
Do not copy heuristic_v0 wholesale into heuristic_hl.
```

It is okay to compare against `heuristic_v0`, but `heuristic_hl` should evolve through evidence-backed HL cycles.

## 4. Files That Matter

Core environment:

```text
tetris_env/core.py
tetris_env/env.py
tetris_env/action_space.py
tetris_env/features.py
tetris_env/replay.py
```

Do not modify core rules unless a test proves an environment bug.

HL and analysis:

```text
agents/heuristic_hl.py
analysis/risk_metrics.py
analysis/failure_miner.py
experiments/run_eval.py
experiments/challenge_suite.py
experiments/run_hl_cycle.py
docs/HL_MEMORY.md
docs/FAILURE_TAXONOMY.md
```

Tests:

```text
tests/
```

Visualization:

```text
visualizer/replay_theater.html
visualizer/versus_arena.html
visualizer/assets/js/
visualizer/assets/css/
```

## 5. What Was Changed for the Clean Random HL Baseline

The following files were updated so the project clearly starts HL from random:

```text
agents/heuristic_hl.py
tests/test_hl_soft_failure_regression.py
README.md
docs/EXPERIMENT_PLAN.md
docs/AGENT_HANDOFF.md
docs/ARCHITECTURE.md
docs/INTERFACE.md
experiments/run_hl_cycle.py
```

Key changes:

- `heuristic_hl` no longer contains the old two-step heuristic.
- Old emergency-mode assumptions were removed from tests.
- Documentation now says HL starts from a random seed policy.
- `run_hl_cycle.py` no longer applies an old hard-coded emergency-threshold patch.

The clean baseline was verified with:

```powershell
pytest
```

Result:

```text
41 passed
```

## 6. HL Cycle Concept

HL is not online code modification during gameplay.

There are two layers:

### Runtime Decision Layer

During a game, `heuristic_hl.act(obs, legal_actions)` chooses one action.

At the clean baseline, it chooses randomly.

Future versions may:

- simulate legal placements
- evaluate board features
- use one-step or two-step lookahead
- output richer `decision_info`

### HL Iteration Layer

After one or more games, a coding agent:

1. Reads summaries
2. Reads replay files
3. Mines failure events
4. Identifies a target failure
5. Modifies HL-owned code
6. Adds regression tests
7. Re-runs evaluation
8. Accepts or rejects the change
9. Records the result in artifacts and `HL_MEMORY.md`

## 7. Evidence Files for an HL Cycle

Each cycle should produce structured evidence:

```text
artifacts/hl_cycles/cycle_001/
  cycle_summary.json
  replays/
  failures/
```

Recommended run outputs:

```text
artifacts/runs/cycle_001_before/
artifacts/runs/cycle_001_after/
artifacts/runs/cycle_001_holdout/

artifacts/replays/cycle_001_before/
artifacts/replays/cycle_001_after/
artifacts/replays/cycle_001_holdout/

artifacts/failures/cycle_001_before_failure_events.jsonl
```

`cycle_summary.json` should record:

- cycle id
- accepted or rejected
- target failure
- hypothesis
- before metrics
- after metrics
- holdout metrics
- changed files
- tests added or changed
- replay paths
- failure events path
- final decision
- next recommended target

## 8. Acceptance Rule

An HL cycle should be accepted only if:

- `pytest` passes
- after metrics improve meaningfully over before
- holdout does not catastrophically regress
- the target failure does not get worse without explanation
- the code change is understandable and scoped

If a change makes the agent worse:

```text
Reject it.
Revert strategy code.
Keep the rejected cycle evidence.
Record the lesson in docs/HL_MEMORY.md.
```

This is important. A rejected cycle is still useful scientific evidence.

## 9. Metrics to Compare

Use these metrics from `summary.csv` and `trials.jsonl`:

```text
mean_steps
mean_lines
mean_reward
mean_final_risk
mean_max_risk
mean_risk_auc
mean_hole_creation_count
mean_covered_hole_creation_count
done_reason
```

For a random starting policy, the first goal is usually:

```text
increase mean_steps
```

Later goals can focus on:

- reducing holes
- reducing covered holes
- reducing risk_auc
- improving line clears
- avoiding top-out

## 10. Standard First HL Cycle Prompt

Use this prompt for a model/agent working inside one copied project folder:

```text
You are responsible for tetris-hl-lab Heuristic Learning Cycle 001.

Goal:
Start from the current random-seed heuristic_hl and make heuristic_hl stronger using replay, summary, failure events, tests, and HL_MEMORY.md.

This is not neural-network training. Do not introduce torch, DQN, or NN training.

Current assumptions:
- heuristic_hl is currently a seeded uniform-random legal-action policy.
- heuristic_v0 is a fixed hand-written baseline and must not be modified.
- random_agent is a sanity baseline and must not be modified.
- tetris_env/core.py and tetris_env/env.py define stable environment rules and must not be modified.

Allowed modifications:
- agents/heuristic_hl.py
- tests/test_hl_*.py
- docs/HL_MEMORY.md
- artifacts/hl_cycles/cycle_001/
- analysis/ tools only if necessary for failure/risk analysis

Forbidden modifications:
- tetris_env/core.py
- tetris_env/env.py
- agents/heuristic_v0.py
- agents/random_agent.py
- nn/
- reward rules
- piece generation rules
- environment mechanics

Run:
pytest

Before eval:
python experiments/run_eval.py --agent heuristic_hl --episodes 8 --seed 20 --max-steps 250 --save-replay --max-replay-episodes 8 --out-dir artifacts/runs/cycle_001_before --replay-dir artifacts/replays/cycle_001_before

Mine failures:
python analysis/failure_miner.py --replay-dir artifacts/replays/cycle_001_before --out artifacts/failures/cycle_001_before_failure_events.jsonl

Read:
- artifacts/runs/cycle_001_before/summary.csv
- artifacts/runs/cycle_001_before/trials.jsonl
- artifacts/failures/cycle_001_before_failure_events.jsonl
- docs/HL_MEMORY.md
- docs/FAILURE_TAXONOMY.md
- agents/heuristic_hl.py

Choose one target failure.

Implement one small, explainable improvement to heuristic_hl.

Requirements for heuristic_hl:
- act(obs, legal_actions) returns action or (action, decision_info)
- returned action must be legal
- decision_info should include method, reason, selected_action, score_breakdown, and top_candidates
- code should remain readable and easy for later HL cycles to modify

Add or update regression tests for the target failure.

Run:
pytest

After eval:
python experiments/run_eval.py --agent heuristic_hl --episodes 8 --seed 20 --max-steps 250 --save-replay --max-replay-episodes 8 --out-dir artifacts/runs/cycle_001_after --replay-dir artifacts/replays/cycle_001_after

Holdout eval:
python experiments/run_eval.py --agent heuristic_hl --episodes 8 --seed 1000 --max-steps 250 --save-replay --max-replay-episodes 8 --out-dir artifacts/runs/cycle_001_holdout --replay-dir artifacts/replays/cycle_001_holdout

Compare before, after, and holdout.

Accept if:
- pytest passes
- mean_steps, mean_lines, or mean_reward clearly improves
- target failure does not obviously worsen
- holdout does not catastrophically regress

If not accepted:
- revert heuristic_hl strategy changes
- keep rejected evidence
- record rejected cycle

Write:
- artifacts/hl_cycles/cycle_001/cycle_summary.json
- docs/HL_MEMORY.md

Final report should include:
- changed files
- strategy explanation
- pytest result
- before / after / holdout metrics
- accepted or rejected
- replay paths
- next recommended target
```

## 11. Recommended Folder Strategy for Multiple Models

The user decided not to use Git branches for model comparison. Instead, use copied folders.

Recommended structure:

```text
E:\Built\TetrisHlLab_DS
E:\Built\TetrisHlLab_GPT
E:\Built\TetrisHlLab_Qwen
```

Each folder should start from the exact same clean baseline.

Do not copy artifacts or memory from one model folder into another during independent comparison.

Each model should produce its own:

```text
artifacts/hl_cycles/cycle_001/
docs/HL_MEMORY.md
agents/heuristic_hl.py
```

## 12. Visualization Notes

Replay visualization exists:

```text
visualizer/replay_theater.html
visualizer/versus_arena.html
```

Versus Arena can compare up to three replay windows.

Replay display `Score` is the environment reward/game score, not the internal heuristic score.

Future useful visual improvement:

```text
Add a reasoning panel showing decision_info:
- selected_action
- score_breakdown
- top_candidates
- failure/risk metrics
```

## 13. Important Clarifications

HL does not mean the agent edits code while a piece is falling.

HL means:

```text
play games -> save replay -> analyze failure -> change heuristic code -> test -> evaluate -> accept/reject -> record memory
```

The clean baseline is deliberately weak. That is good. It makes future model comparisons fair.

The first successful HL cycle will probably introduce a simple one-step heuristic:

- avoid holes
- avoid high stacks
- reward line clears
- reduce bumpiness

But the model should justify the change using actual before replay evidence.
