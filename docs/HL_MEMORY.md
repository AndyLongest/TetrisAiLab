# HL Memory

## Cycle 001 — accepted

### Target
`new_hole_created` — random policy created holes aggressively (154 events in 8 episodes), causing rapid top-out (mean 25.5 steps).

### Hypothesis
A one-step greedy scorer that minimises holes after each placement will reduce hole creation, delay top-out, and improve survival.

### Change
Replaced `uniform_random` act() with a one-step lookahead:
- Simulates each legal action via `_simulate(board, piece, action)`
- Scores resulting board with cost function: `holes*10 + max_height*2 + bumpiness*1 - lines_cleared*5`
- Selects action with lowest cost (best board quality)
- Version bumped: `hl_seed_random_v0` → `hl_cycle_001_v1`

### Evidence

| Metric | Before (seed=20) | After (seed=20) | Holdout (seed=1000) |
|---|---|---|---|
| mean_steps | 25.5 | 250.0 | 250.0 |
| mean_lines | 0.25 | 97.75 | 97.75 |
| mean_reward | 50.5 | 14,225 | 14,350 |
| mean_max_risk | 1,755 | 175.6 | 244.2 |
| mean_risk_auc | 22,284 | 15,384 | 19,040 |
| mean_hole_creation | 19.25 | 12.25 | 13.25 |
| mean_covered_hole_creation | 17.5 | 17.625 | 18.75 |

All after/holdout episodes survive to max_steps (250). Before episodes all top-out by ~26 steps.

### Tests
- `test_heuristic_hl_cycle_001_contract`: verifies mode, method, score_breakdown structure
- `test_cycle_001_prefers_fewer_holes`: verifies cost breakdown on empty board
- `test_cycle_001_hole_minimiser_on_partial_board`: verifies scoring works after placements
- All existing regression tests pass (43 total)

### Decision: ACCEPTED

### Next recommended target
`new_covered_hole_created` — covered-hole creation rate per step is low but the agent creates covered holes occasionally when stacking. A small weight tuning or additional term could reduce this further.

## Cycle 002 — rejected

### Target
`new_covered_hole_created` — 141 events in 8 episodes. The cost function had no covered_hole penalty.

### Hypothesis
Adding a `covered_holes * 8.0` term to the cost function will reduce covered-hole creation.

### Change
Added `count_covered_holes(board) * 8.0` to `_score_board`. Version `hl_cycle_001_v1` → `hl_cycle_002_v1`.

### Evidence

| Metric | Before (seed=20) | After (seed=20) | Holdout (seed=1000) |
|---|---|---|---|
| mean_steps | 250.0 | 250.0 | 237.75 |
| mean_lines | 97.75 | 95.875 | 90.25 |
| mean_reward | 14,225 | 15,113 | 14,563 |
| mean_max_risk | 175.6 | 352.9 | 552.8 |
| mean_covered_hole_creation | 17.625 | 3.875 | 6.75 |

Holdout: 1 episode top-out at step 152. Covered holes dropped 78% but risk metrics worsened.

### Decision: REJECTED
The covered_hole penalty was too aggressive (weight 8.0). It caused the agent to avoid spreading pieces laterally, leading to taller stacks, higher risk, and one holdout top-out. The concept is sound but needs a lighter touch (e.g. weight 3.0-4.0) or coupling with a well-filling incentive.

### Next recommended target
`blocked_i_well` — 82 blocked_i_well events in cycle_002_before. Deep wells beside tall stacks block I-piece usage. An `aggregate_height` penalty or well-avoidance term could improve board flatness without the destabilizing effect of the covered_hole term.

## Cycle 003 — rejected

### Target
`blocked_i_well` — 82 events. The cost function had no aggregate_height penalty.

### Hypothesis
Adding `aggregate_height * 0.5` (gentle weight) will reduce well formations by encouraging lower stacks without destabilizing.

### Change
Added `aggregate_height(board) * 0.5` to `_score_board`. Version `hl_cycle_001_v1` → `hl_cycle_003_v1`.

### Evidence

| Metric | Before (seed=20) | After (seed=20) | Holdout (seed=1000) |
|---|---|---|---|
| mean_steps | 250.0 | 250.0 | 250.0 |
| mean_lines | 97.75 | 96.5 | 96.25 |
| mean_reward | 14,225 | 14,050 | 12,900 |
| mean_hole_creation | 12.25 | 18.0 | 17.625 |
| mean_covered_hole_creation | 17.625 | 23.25 | 22.125 |

Every metric worsened. aggregate_height is redundant with max_height and dilutes the hole-minimization signal.

### Decision: REJECTED
Lesson: don't add features that are redundant with existing terms. The cost function was better before.

### Next recommended target
Increase line_clear incentive — the `lines_cleared * 5.0` bonus may be too small relative to penalties. Boosting it could improve rewards without adding conflicting penalties.

## Cycle 004 — rejected

### Target
General board quality — the `lines_cleared * 5.0` bonus was hypothesized to be too small.

### Hypothesis
Boosting `lines_cleared` weight from 5.0 to 8.0 encourages more line clears without conflicting penalties.

### Change
Changed `- lines_cleared * 5.0` to `- lines_cleared * 8.0` in `_score_board`. Version `hl_cycle_001_v1` → `hl_cycle_004_v1`.

### Evidence

| Metric | Before (seed=20) | After (seed=20) | Holdout (seed=1000) |
|---|---|---|---|
| mean_steps | 250.0 | 250.0 | 250.0 |
| mean_lines | 97.75 | 95.75 | 97.125 |
| mean_reward | 14,225 | 13,975 | 13,163 |
| mean_hole_creation | 12.25 | 17.625 | 18.125 |
| mean_covered_hole_creation | 17.625 | 22.0 | 20.25 |

Hole creation and risk increased. Stronger line-clear incentive caused risky stacking to chase clears.

### Decision: REJECTED
Lesson: scaling existing weights disrupts the balance. The cycle_001 cost function is near-optimal for one-step lookahead.

### Key insight from cycles 002-004
All three post-cycle-001 modifications failed because the one-step lookahead architecture with the cycle_001 cost function is already near its performance ceiling. Adding terms or changing weights consistently unbalances the scoring. The next phase should consider architectural changes (e.g., two-step lookahead, piece-specific heuristics) rather than cost-function tuning.

### Next recommended target
Multi-step lookahead or piece-specific well preservation.
