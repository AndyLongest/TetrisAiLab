# Tetris HL Lab Interface

This project uses a small Gym-like interface focused on reproducible landing-action experiments.

## Environment

```python
from tetris_env import TetrisEnv

env = TetrisEnv()
obs = env.reset(seed=0)
obs, reward, done, info = env.step(action_id)
```

Board size is fixed at `20 x 10`. Random pieces use a seeded 7-bag generator. Each observation exposes exactly one `current_piece` and one `next_piece`. Hold is not implemented.

## Observation

`reset()` and `step()` return an observation dictionary:

```json
{
  "board": [[0, 0, "..."]],
  "current_piece": "T",
  "next_piece": "I",
  "legal_actions": [0, 1, 2]
}
```

- `board`: 20 rows by 10 columns, where `0` is empty and `1` is occupied.
- `current_piece`: one of `I, O, T, S, Z, J, L`.
- `next_piece`: next piece from the same seeded 7-bag sequence.
- `legal_actions`: action ids that can be placed for the current board and piece without locking above the board.

## Action

Actions are landing actions, not low-level key presses.

```text
action_id = rotation * 10 + x
```

- `rotation`: index into the piece's unique normalized rotations.
- `x`: left x position of the rotated piece bounding box.

Use `tetris_env.action_space.encode_action(rotation, x)` and `decode_action(action_id)`.

Illegal actions are detected by `inspect_action(board, piece, action_id)`. If passed to `env.step()`, the episode terminates with `reward = -100.0` and `info.invalid_action = true`.

## Reward

The first-phase environment uses a simple stable reward:

```text
reward = 1 + 100 * lines_cleared^2
```

Invalid actions receive `-100.0` and terminate the episode.

## Done

`done` becomes true when:

- an illegal action is submitted, or
- after a valid placement, the next current piece has no legal landing actions.

## Info

For valid actions, `info` contains:

```json
{
  "invalid_action": false,
  "placed_piece": "T",
  "placement": {"rotation": 0, "x": 3, "y": 17},
  "lines_cleared": 1,
  "total_lines": 4,
  "steps": 18
}
```

For invalid actions, `info` contains:

```json
{
  "invalid_action": true,
  "invalid_reason": "rotation_out_of_range",
  "action": 99
}
```

## Replay Format

Compact legacy replay files are JSON:

```json
{
  "version": 1,
  "seed": 0,
  "agent": "heuristic_v0",
  "actions": [4, 12, 2],
  "metadata": {"max_steps": 500}
}
```

`tetris_env.replay.run_replay(replay)` replays the action list from the seed and returns final board, total reward, line count, and per-step info.

Visual replay files use version `2`:

```json
{
  "version": 2,
  "format": "tetris-hl-lab.visual_replay",
  "agent": {"name": "heuristic_hl", "version": "hl_seed_random_v0", "run_name": "demo"},
  "seed": 0,
  "board_size": {"height": 20, "width": 10},
  "steps": [
    {
      "step": 1,
      "current_piece": "T",
      "next_piece": "I",
      "action": {"id": 4, "rotation": 0, "x": 4},
      "board_before": [[0]],
      "board_after": [[0]],
      "score": 1.0,
      "reward": 1.0,
      "lines_cleared": 0,
      "total_lines": 0,
      "done": false,
      "decision_info": {
        "method": "heuristic_hl",
        "mode": "random_seed",
        "reason": "uniform random legal action; HL starts with no handcrafted heuristic knowledge",
        "score_breakdown": {"legal_action_count": 34, "policy": "uniform_random"}
      }
    }
  ],
  "final_summary": {
    "score": 1.0,
    "lines": 0,
    "pieces": 1,
    "done": false,
    "done_reason": "max_steps"
  }
}
```

`board_before` and `board_after` are snapshots for visualization and failure analysis. They must not be used by NN baseline training unless that experiment explicitly defines an observation contract independent from HL-generated data.

## Isolation Rule

The NN baseline lives under `nn/` and must not import HL agents, HL memory, HL generated data, or HL feature weights. HL may use search, feature engineering, replay analysis, regression tests, and memory, but should not modify stable environment rules during normal iteration.
