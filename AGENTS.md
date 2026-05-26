# Agent Instructions

When the user says `开始训练`, generate an evolution branch node for the current
coding-model line:

1. Follow the same required reading and boundaries as an HL cycle.
2. Run one focused HL learning cycle for `agents/heuristic_hl.py`.
3. Choose the branch id from the current model name when obvious:
   - DeepSeek models: `deepseek_hl`
   - GLM 4.7 models: `glm4_7_hl`
   - Otherwise use a lowercase model slug and report it.
4. After accepting or rejecting the cycle, record a replay node:
   ```powershell
   python experiments/add_hl_evolution_node.py --branch <branch_id> --seed 20 --max-steps 250
   ```
5. Rebuild the manifest without deleting existing branch replays:
   ```powershell
   python experiments/build_evolution_tree.py --skip-nn
   ```

When the user says `开始学习`, run a Heuristic Learning cycle for
`agents/heuristic_hl.py`.

## Required Reading

Read these files before changing code:

1. `docs/AGENT_HANDOFF.md`
2. `docs/HL_MEMORY.md`
3. `docs/FAILURE_TAXONOMY.md`
4. `docs/RUNBOOK.md`

## Boundaries

- Only `agents/heuristic_hl.py`, focused HL tests, and `docs/HL_MEMORY.md` are
  HL-owned by default.
- Do not modify `tetris_env/core.py` unless a failing test proves a rules bug.
- Do not modify `agents/heuristic_v0.py`, `agents/random_agent.py`,
  `agents/heuristic_hl_seed.py`, or `agents/heuristic_hl_hole_avoidance.py`
  during an HL cycle.
- Do not let NN code import HL memory, HL generated data, or HL-specific
  heuristic weights.
- Replay and visualizer code may observe state but must not affect game rules
  or agent decisions.

## Learning Cycle

1. Run `pytest`.
2. Run a before evaluation:
   ```powershell
   python experiments/run_eval.py --agent heuristic_hl --episodes 8 --seed 20 --max-steps 250 --save-replay --max-replay-episodes 8 --out-dir artifacts/runs/hl_before --replay-dir artifacts/replays/hl_before
   ```
3. Mine failures:
   ```powershell
   python analysis/failure_miner.py --replay-dir artifacts/replays/hl_before --out artifacts/failures/hl_before_failure_events.jsonl
   ```
4. Pick one failure target and make one focused policy change.
5. Add or update a regression test that captures the target behavior.
6. Run after and holdout evaluations:
   ```powershell
   python experiments/run_eval.py --agent heuristic_hl --episodes 8 --seed 20 --max-steps 250 --save-replay --max-replay-episodes 8 --out-dir artifacts/runs/hl_after --replay-dir artifacts/replays/hl_after
   python experiments/run_eval.py --agent heuristic_hl --episodes 8 --seed 1000 --max-steps 250 --save-replay --max-replay-episodes 8 --out-dir artifacts/runs/hl_holdout --replay-dir artifacts/replays/hl_holdout
   ```
7. Accept the change only if score, lines, and survival do not regress and the
   target risk/failure metric improves.
8. Record the result in `docs/HL_MEMORY.md`, including accepted or rejected
   status and evidence.

The helper script `python experiments/run_hl_cycle.py ...` may be used to
collect evaluations and failure events, but the coding agent remains
responsible for choosing and validating the policy change.
