# Architecture

## Module Map

```text
tetris_env/
  core.py          Stable board mechanics: pieces, rotations, collision, clear lines.
  env.py           Gym-like wrapper: reset, step, legal_actions, render_text.
  action_space.py  action_id <-> rotation/x conversion and legality inspection.
  features.py      Board feature extraction for agents and tests.
  replay.py        Compact and visual replay persistence.

agents/
  base.py          Shared act() return normalization.
  random_agent.py  Random legal action baseline.
  heuristic_v0.py  Fixed static baseline.
  heuristic_hl.py  HL-owned current accepted policy.
  heuristic_hl_seed.py Original seeded random HL policy for clean restarts.
  heuristic_hl_hole_avoidance.py Historical GLM comparison policy.
  nn_agent.py      Loads trained NN checkpoints and returns legal actions.

nn/
  encoder.py       Observation and legal-action mask encoding.
  dqn.py           Action-conditioned DQN architecture.
  trainer.py       DQN training loop, target network, checkpointing.
  replay_buffer.py Experience replay storage.

experiments/
  run_eval.py          Runs an agent for N episodes.
  compare_one_seed.py  Runs multiple agents on one seed.
  train_nn_and_replay.py Trains/evaluates the NN baseline.

visualizer/
  replay_viewer.html   Simple static replay viewer.
  replay_theater.html  Single replay classroom view.
  versus_arena.html    Multi-window replay/user arena.
  evolution_tree.html  Manifest-driven policy evolution tree.
  assets/css/          Viewer styles.
  assets/js/           Viewer logic.
```

## Data Flow

```mermaid
flowchart LR
  Env["TetrisEnv"] --> Obs["observation + legal_actions"]
  Obs --> Agent["agent.act(obs, legal_actions)"]
  Agent --> Action["action or (action, decision_info)"]
  Action --> Env
  Env --> Eval["experiments/run_eval.py"]
  Eval --> Summary["summary.csv + trials.jsonl"]
  Eval --> Replay["visual replay JSON"]
  Replay --> Theater["Replay Theater"]
  Replay --> Arena["Versus Arena"]
```

## Stable Contracts

- Board is always `20 x 10`.
- Actions are landing actions: `action_id = rotation * 10 + x`.
- `env.step(action)` is the only mutating environment operation.
- Replay v2 stores `board_before`, `board_after`, action, pieces, score, lines, done, and optional `decision_info`.
- Visualizers replay recorded data. They do not call agents or mutate saved replays.
- Evolution tree manifests organize replay files; they do not define agent behavior.

## Ownership Boundaries

Environment:

- Treat `tetris_env/core.py` as stable rules.
- Use `tetris_env/features.py` for heuristic-readable board features.

Agents:

- `random` and `heuristic_v0` are baselines.
- `heuristic_hl` is allowed to evolve in HL cycles.
- `heuristic_hl_seed` and `heuristic_hl_hole_avoidance` are historical comparison agents.
- `nn` loads checkpoints produced by `nn/` and must remain independent from HL
  agents, HL memory, generated HL data, and hand-tuned HL feature weights.

Neural network:

- The current DQN is `action_conditioned_v1`.
- It still emits 40 landing-action Q-values, but scores each action with a
  shared action-conditioned network instead of unrelated output heads.
- Checkpoint files include `architecture_version`; legacy checkpoints must be
  retrained for the current architecture.
- See [NN_DESIGN.md](NN_DESIGN.md) for the design history and rationale.

Visualizers:

- Top-level HTML files are the public entry points.
- Supporting CSS/JS belongs under `visualizer/assets/`.
