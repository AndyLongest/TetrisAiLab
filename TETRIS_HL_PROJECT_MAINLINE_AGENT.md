# Tetris Heuristic Learning Lab — Agent Project Mainline

> Put this file in the project root. It is written for coding agents such as Codex to read before making changes.

## 0. Project Identity

This repository is a **course/demo-oriented Tetris Heuristic Learning Lab**.

The goal is not only to build a Tetris AI. The goal is to compare different ways of learning or deciding actions in the same Tetris environment:

1. **Random baseline**: chooses a legal placement at random.
2. **Fixed heuristic baseline (`heuristic_v0`)**: hand-written, static, not updated by the HL loop.
3. **Heuristic Learning system (`heuristic_hl`)**: a code-based policy maintained by a coding agent through replay, logs, tests, memory, failure analysis, and iterative patches.
4. **Neural network baseline (`nn_dqn`)**: learns only through environment reward and gradient descent.

Core contrast:

> **NN learns parameters. HL grows and maintains a software system.**

---

## 1. Fixed Project Choices

These choices are already decided and should not be changed casually.

| Item | Decision |
|---|---|
| Project orientation | Course/demo, not a pure benchmark paper |
| Game | Tetris, implemented in this repository |
| Board | 20 × 10 |
| Piece generation | Seed-controlled, preferably 7-bag |
| Observation | Board + current piece + next piece |
| Next piece | Enabled |
| Hold piece | Disabled in the first version |
| Action interface | Placement action, not low-level key presses |
| Action format | `rotation + x_position`, often encoded as `action_id = rotation * 10 + x` |
| Replay | Required for demo, debugging, and HL feedback |
| NN relation to HL | Strictly separated; NN must not use HL rules, HL data, or HL feature weights |
| HL target | Strong, explainable, replayable, self-improving code-based system |

---

## 2. Repository-Level Design Principle

All agents should use the same environment interface:

```python
obs = env.reset(seed=seed)
legal_actions = env.legal_actions()
action = agent.act(obs, legal_actions)
obs, reward, done, info = env.step(action)
```

Agents may optionally return explanation metadata:

```python
action, decision_info = agent.act(obs, legal_actions)
```

If `decision_info` exists, it should be saved into replay so the visualizer can show not only what the agent did, but why it did it.

---

## 3. Project Mainline

### Stage 0 — Project Positioning

Define the repository as a course/demo-oriented Tetris HL Lab.

The repository should show how different methods play the same Tetris game and how their learning mechanisms differ.

Deliverables:

- `README.md`
- `AGENTS.md`
- `docs/EXPERIMENT_PLAN.md`
- `docs/INTERFACE.md`

---

### Stage 1 — Tetris Environment

Implement a reproducible Tetris environment.

Required features:

- 20 × 10 board
- current piece and next piece
- seed-controlled piece sequence
- legal placement enumeration
- placement action interface
- deterministic `reset` / `step`
- line clearing
- top-out detection
- replay saving

Core files may include:

```text
tetris_env/core.py
tetris_env/pieces.py
tetris_env/env.py
tetris_env/action_space.py
tetris_env/features.py
tetris_env/replay.py
```

Environment rules should be treated as stable. The HL loop should not modify them unless there is a genuine bug.

---

### Stage 2 — Basic Agents

Implement the first comparable agents:

```text
agents/random_agent.py
agents/heuristic_v0.py
agents/heuristic_hl.py
```

#### `random_agent`

Purpose:

- sanity baseline
- checks that the environment, legal actions, evaluation, and replay pipeline work

Behavior:

- randomly choose one legal placement
- support seed-based reproducibility

#### `heuristic_v0`

Purpose:

- fixed hand-written heuristic baseline
- should not participate in future HL self-modification

Behavior:

- one-step placement evaluation
- simple weighted features, such as lines cleared, holes, aggregate height, max height, and bumpiness
- readable, static, and easy to explain

#### `heuristic_hl`

Purpose:

- initial seed of the Heuristic Learning system
- this is the policy that the coding agent may later improve

Behavior:

- use legal placement enumeration
- use next piece for 2-step lookahead
- support explainable scoring
- save rich `decision_info`
- keep code modular and maintainable

Suggested structure:

```text
evaluate_candidate(...)
evaluate_board_hl(...)
choose_action(...)
maybe_emergency_weights(...)
explain_decision(...)
```

---

### Stage 3 — Replay and Visualization

Implement visible playback so the project can be demonstrated in class.

Goal:

> A user should be able to watch a chosen agent play Tetris, as if the computer is playing by itself.

Preferred design:

1. Agent plays one or more episodes.
2. The run saves replay files.
3. A command-line or web viewer loads the replay and plays it back.

The visualization layer must not affect environment logic or agent behavior.

Suggested files:

```text
visualizer/play_replay.py
visualizer/replay_viewer.html
visualizer/replay_viewer.js
visualizer/replay_viewer.css
```

Replay should contain:

- agent name
- agent version / run name
- seed
- board size
- current piece
- next piece
- action
- board before action
- board after action
- score
- lines
- optional `decision_info`
- final summary

---

### Stage 4 — Same-Seed Multi-Agent Comparison

Run multiple agents on the same seed and compare their behavior.

Purpose:

- show how different methods respond to the same piece sequence
- generate clear course/demo material

Example command shape:

```bash
python experiments/compare_one_seed.py --agents random heuristic_v0 heuristic_hl --seed 42 --save-replay
```

Expected output:

- summary table
- replay paths for each agent
- score / lines / pieces survived

Future comparison should include `nn_dqn` after Stage 6.

---

### Stage 5 — HL Automatic Loop

This is the current major stage.

Codex acts as the **HL maintainer**.

The maintainer reads:

- evaluation summaries
- replay files
- failure events
- tests
- `docs/HL_MEMORY.md`
- `docs/FAILURE_TAXONOMY.md`

Then it may modify:

- `agents/heuristic_hl.py`
- `tetris_env/features.py`
- `analysis/risk_metrics.py`
- `analysis/failure_miner.py`
- `tests/test_regression_cases.py`
- `docs/HL_MEMORY.md`
- `docs/FAILURE_TAXONOMY.md`

It should not casually modify:

- Tetris core rules
- environment action semantics
- fixed baselines
- NN baseline

#### Important Stage 5 Update: Failure Is Not Only Death

The current `heuristic_hl` may be strong enough to survive many hundreds or thousands of pieces. Therefore, the HL loop should not wait for `top out` as the only failure signal.

The maintainer must use **soft failures / quality failures**.

Examples:

- new hole created
- new covered hole created
- max height jump
- bumpiness jump
- blocked I-piece well
- high-risk state
- risk-score spike
- line clear with bad structure
- emergency mode too late or missing
- dev seeds strong but holdout seeds worse
- strategy becoming too complex to maintain

The objective becomes:

> Improve board health and long-term stability, not merely survival.

Suggested risk metrics:

```text
risk_score =
    8 * covered_holes
  + 5 * holes
  + 2 * max_height
  + 0.8 * aggregate_height
  + 1.2 * bumpiness
  + 4 * blocked_well_score
  + 10 * danger_zone
```

Each evaluation should record not only final score, but also:

- final risk
- max risk
- mean risk
- risk AUC
- max height peak
- holes peak
- covered holes peak
- hole creation count
- covered hole creation count
- worst step by risk

#### Stage 5 HL Cycle

A healthy HL cycle should look like this:

```text
1. Run tests.
2. Evaluate current heuristic_hl.
3. Save replay.
4. Mine hard and soft failures.
5. Pick the most important failure type.
6. Read HL_MEMORY and FAILURE_TAXONOMY.
7. Make one focused patch to heuristic_hl or related features.
8. Add or update a regression test.
9. Re-run tests.
10. Re-evaluate dev seeds.
11. Re-evaluate holdout seeds.
12. Accept the patch only if it improves risk/quality without obvious performance collapse.
13. Update HL_MEMORY with what was learned.
```

Acceptance should consider:

- score
- lines
- pieces survived
- risk AUC
- covered holes
- max height
- holdout stability
- code maintainability

---

### Stage 6 — Independent NN Baseline

Implement a neural network baseline, probably DQN or another simple RL baseline.

Strict rule:

> The NN baseline must not use HL rules, HL-generated replays, HL feature weights, or HL memory.

Allowed:

- environment observations
- environment reward
- replay buffer generated by its own interaction
- gradient descent

Not allowed:

- imitation of `heuristic_hl`
- training on HL replay
- copying HL scoring features as privileged input unless the experiment explicitly labels this as a separate ablation

The NN baseline is not required to beat HL. Its role is to represent the gradient-based learning paradigm.

---

### Stage 7 — Course Demo Report

Final presentation should show:

1. Same environment, different methods.
2. Random / heuristic_v0 / heuristic_hl / nn_dqn comparison.
3. Same-seed replay comparison.
4. HL memory evolution.
5. Failure events and how the maintainer fixed them.
6. Regression tests that preserve old abilities.
7. Score and risk curves.
8. Difference between NN parameter learning and HL system maintenance.

Suggested final message:

> In this environment, NN updates parameters through gradient descent, while HL updates a software system through replay, tests, memory, and code patches. The project demonstrates that when feedback is clear and the environment is reproducible, a heuristic system can become a strong, maintainable, and explainable learner.

---

## 4. Agent Operating Rules

Any coding agent working in this repository should follow these rules.

### General Rules

1. Read this file first.
2. Read `README.md`, `AGENTS.md`, and `docs/INTERFACE.md` before making changes.
3. Do not rewrite the whole project unless explicitly asked.
4. Prefer small, focused, testable patches.
5. Keep the environment stable.
6. Keep HL and NN clearly separated.
7. Preserve replay determinism.
8. Save evidence: summaries, replays, failure events, and memory updates.

### When Modifying `heuristic_hl`

1. Explain the failure being addressed.
2. Make one conceptual change per cycle.
3. Keep scoring interpretable.
4. Add or update regression tests.
5. Compare dev and holdout seeds.
6. Update `docs/HL_MEMORY.md`.
7. Avoid unmaintainable piles of magic `if` statements.
8. If complexity grows, refactor or compress rules.

### When Modifying Evaluation

Evaluation should produce machine-readable artifacts:

```text
artifacts/runs/
artifacts/replays/
artifacts/failures/
artifacts/plots/
```

Reports should include:

- command run
- agent name
- seed range
- episodes
- max pieces
- score
- lines
- pieces survived
- risk metrics
- replay paths

---

## 5. Current Status

The project is currently at:

```text
Stage 5 — HL Automatic Loop
```

More specifically, the current focus is:

```text
soft-failure-driven HL maintainer
```

Reason:

- `heuristic_hl` is already strong and may survive 500+ pieces.
- Death/top-out is too sparse as a feedback signal.
- The maintainer should learn from board quality problems such as holes, covered holes, high risk, height jumps, well damage, and holdout degradation.

Current priority:

1. Add or verify risk metrics.
2. Add or verify failure mining from replay.
3. Make `run_hl_cycle.py` select episodes by soft-failure severity, not only by death.
4. Use these failures to guide focused patches to `heuristic_hl`.
5. Keep replay, memory, and regression tests updated.

---

## 6. Minimal Command Checklist

Typical commands may include:

```bash
pytest
```

```bash
python experiments/run_eval.py --agent random --episodes 20 --seed 0 --save-replay
python experiments/run_eval.py --agent heuristic_v0 --episodes 20 --seed 0 --save-replay
python experiments/run_eval.py --agent heuristic_hl --episodes 20 --seed 0 --save-replay
```

```bash
python experiments/compare_one_seed.py --agents random heuristic_v0 heuristic_hl --seed 42 --save-replay
```

```bash
python analysis/failure_miner.py --replay-dir artifacts/replays --out artifacts/failures/failure_events.jsonl
```

```bash
python experiments/run_hl_cycle.py --episodes 50 --seed 0 --holdout-seed 10000 --max-pieces 2000 --run-name hl_cycle_soft_failure_001
```

If command names differ in the actual repository, use the closest existing scripts and update documentation accordingly.

---

## 7. Definition of Done for the Current Stage

Stage 5 is working when:

1. `heuristic_hl` can be evaluated automatically.
2. Replays are saved and playable.
3. Failure events are mined even when the game does not end.
4. The maintainer can identify a concrete failure type.
5. The maintainer can make a focused patch.
6. Tests pass after the patch.
7. Dev and holdout evaluations are compared.
8. `docs/HL_MEMORY.md` records the learning result.
9. A replay or summary can demonstrate the improvement.

