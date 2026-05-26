# Neural Network Design Notes

This document records the design history of the NN baseline. The baseline must
remain independent from the HL system: no HL agents, HL memory, generated replay
analysis, or fixed heuristic weights are imported by `nn/`.

## Goal

The NN path is a gradient-trained DQN baseline for the same landing-action
Tetris environment used by the other agents.

It should learn from environment reward and legal action masks, not from a
hand-written Tetris policy. Architecture changes are allowed when they improve
the network's inductive bias while preserving that NN/DQN identity.

## V0: Flat Action-Head DQN

The original DQN encoded:

- the `20 x 10` board as flattened cells,
- one-hot current and next pieces,
- a fixed action space of 40 landing actions, where
  `action_id = rotation * 10 + x`.

The model used a convolutional board trunk followed by an MLP that emitted 40
Q-values directly.

```text
Q(s) -> [Q(action 0), Q(action 1), ..., Q(action 39)]
```

This was a valid DQN, but it had a weak inductive bias for Tetris landing
actions. The 40 outputs were independent labels, even though nearby landing
positions are structurally related. As a result, the model could learn action
identifier preferences such as "this side of the board tends to be good" instead
of learning how to evaluate a landing placement in context.

Observed failure mode:

- The trained policy often filled one side of the board, then the other side,
  then reached game over.
- Training logs from earlier runs showed many `loss: NaN` rows and `q_mean: 0.0`,
  indicating numerical collapse in addition to weak policy learning.

## Numerical Stability Issue

The old Bellman update masked illegal next actions with `-inf`. For terminal
states, `next_legal_mask` can be entirely false. That makes the next-state max
Q-value `-inf`, and the terminal multiplier can produce invalid arithmetic such
as `0 * -inf`, contaminating the target with `NaN`.

The trainer now handles terminal states explicitly:

- Double-DQN style update: the online model selects the next action, the target
  model evaluates it.
- If no next legal action exists, the bootstrapped next value is forced to `0`.
- Huber loss (`smooth_l1_loss`) is used instead of MSE for more stable TD
  updates.
- Non-finite loss is detected and skipped rather than applied to the optimizer.

This does not change the reward function or introduce a non-NN policy. It only
keeps DQN targets finite.

## V1: Action-Conditioned DQN

The current model is `DQN.architecture_version = "action_conditioned_v1"`.

It still returns 40 Q-values and is trained as a DQN. The key change is that the
40 actions are scored by a shared action-conditioned scorer instead of 40 mostly
independent output heads.

Conceptually:

```text
Q(s, a) = shared_scorer(state_embedding, action_features)
```

For each candidate action, the model receives:

- rotation one-hot,
- normalized `x`,
- distance from board center,
- a five-column local height window around the target `x`,
- local height deltas.

The state embedding receives:

- convolutional board features,
- current and next piece encoding,
- board height profile features: per-column heights, average height, max height,
  and roughness.

The final Q-values use a dueling-style decomposition:

```text
Q(s, a) = V(s) + A(s, a) - mean_a A(s, a)
```

This keeps the model neural and trainable end-to-end while encouraging it to
learn "how good is this landing placement for this board" rather than "how good
is action id 17 in general".

## Why This Should Learn Better

The improved design matches the structure of the action space:

- Adjacent `x` positions can share learning signal.
- Similar rotations and local board shapes are evaluated by the same scorer.
- The model sees compact height information that is hard for a tiny conv net to
  extract reliably from sparse board cells alone.
- Position bias is reduced because action quality depends on local context, not
  an isolated output head.

No fixed Tetris scoring rule is embedded. The network is not told that holes,
bumpiness, or aggregate height are good or bad. It only receives additional
state/action inputs and learns their weights from reward.

## Checkpoint Compatibility

V1 checkpoints include `architecture_version`.

Legacy V0 checkpoints do not match the V1 parameter shapes. Loading a legacy
checkpoint now raises a clear error instructing the user to retrain the NN
checkpoint instead of exposing a long PyTorch shape mismatch.

Retrain with:

```powershell
python experiments/train_nn_and_replay.py --run-id nn_dqn_action_conditioned_v1 --total-steps 50000 --seed 42 --eval-episodes 8 --max-steps 500 --save-replay
```

## Verification

After the V1 change:

- NN-focused tests pass.
- Full repository tests pass.
- A short 300-step training smoke test produced finite losses only.
- A regression test covers terminal transitions with empty next legal masks.
